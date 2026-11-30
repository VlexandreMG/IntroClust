#!/bin/bash
# =============================================================================
#  LE MESSAGER : branche mysql_dev_replica sur mysql_dev
#  (réplication par fichier binlog + position, sans GTID car GTID est OFF sur mysql_dev)
# =============================================================================
#
#  Ce script est exécuté UNE SEULE FOIS par le conteneur "replica-setup".
#  C'est un robot qui tape à ta place les commandes d'installation :
#
#      1. créer la CLÉ (compte replicator) sur le master
#      2. donner au replica l'ADRESSE du master + la CLÉ
#      3. copier les données déjà existantes (la "photo" = dump)
#         + noter la position du binlog où le replica doit commencer
#      4. démarrer la réplication + passer le replica en lecture seule
#
#  Après ça, il s'éteint, et la réplication continue toute seule :
#
#      Pendant le setup :   mysql_dev ◄──── Messager ────► mysql_dev_replica
#      Ensuite, toujours :  mysql_dev ◄── ouvrier IO (clé replicator) ── mysql_dev_replica
#
#  On pourrait faire exactement la même chose à la main avec des "docker exec" :
#  le Messager sert juste à n'avoir qu'une commande (docker compose up -d) et
#  à ce que tout le monde puisse refaire le montage sans se tromper d'ordre.
# =============================================================================

# Au moindre échec, on s'arrête tout de suite (pas d'avancée à l'aveugle)
set -euo pipefail

MASTER_HOST="mysql_dev"        # nom du conteneur master sur le réseau Docker
REPLICA_HOST="mysql-replica"   # nom du service replica sur le réseau Docker

# Les deux "téléphones" du Messager :
#   master  ... -> connexion réseau (TCP 3306) vers mysql_dev
#   replica ... -> connexion réseau vers le replica
# "$@" transmet ce qu'on écrit après (ex : master -e "SELECT 1").
# MYSQL_PWD passe le mot de passe sans l'écrire en clair dans la commande.
master()  { MYSQL_PWD="$MASTER_ROOT_PASSWORD" mysql -h "$MASTER_HOST"  -uroot "$@"; }
replica() { MYSQL_PWD="$MYSQL_ROOT_PASSWORD"  mysql -h "$REPLICA_HOST" -uroot "$@"; }

# --- Étape 0 : attendre que les deux serveurs répondent (on réessaie toutes les 2 s)
echo "Attente du master et du replica..."
until master  -e "SELECT 1" >/dev/null 2>&1; do sleep 2; done
until replica -e "SELECT 1" >/dev/null 2>&1; do sleep 2; done

# --- Déjà configuré lors d'un précédent "docker compose up" ?
# Si le replica connaît déjà son master, on ne refait PAS la copie :
# on relance juste la réplication et le Messager repart.
if [ -n "$(replica -N -e 'SHOW REPLICA STATUS')" ]; then
  echo "Réplication déjà configurée."
  replica -e "START REPLICA;"
  exit 0
fi

# --- Étape 1 : créer la CLÉ sur le master
# On la crée SUR LE MASTER car c'est lui qui vérifie qui a le droit d'entrer chez lui.
# Pourquoi pas root ? Par sécurité : replicator n'a qu'UN droit (REPLICATION SLAVE),
# lire le binlog. Il ne peut ni lire les tables, ni rien modifier ou supprimer.
# Le compte n'agit pas lui-même : c'est la carte d'accès qu'utilisera l'ouvrier IO.
echo "1) Création du compte replicator sur le master..."
master <<SQL
CREATE USER IF NOT EXISTS 'replicator'@'%' IDENTIFIED BY '${REPLICATION_PASSWORD}';
GRANT REPLICATION SLAVE ON *.* TO 'replicator'@'%';
SQL

# --- Étape 2 : donner au replica l'ADRESSE du master et la CLÉ
# À sa naissance, le replica ne sait même pas qu'un master existe.
#   SOURCE_HOST / SOURCE_PORT       = l'adresse ("va au 3306, rue mysql_dev")
#   SOURCE_USER / SOURCE_PASSWORD   = la clé (compte replicator)
#   GET_SOURCE_PUBLIC_KEY=1         = nécessaire pour l'authentification de MySQL 8
# À faire AVANT le chargement du dump : changer SOURCE_HOST efface la position
# du binlog, et c'est le dump (étape 3) qui apporte cette position.
echo "2) Indique au replica qui est son master..."
replica <<SQL
CHANGE REPLICATION SOURCE TO
  SOURCE_HOST='${MASTER_HOST}',
  SOURCE_PORT=3306,
  SOURCE_USER='replicator',
  SOURCE_PASSWORD='${REPLICATION_PASSWORD}',
  GET_SOURCE_PUBLIC_KEY=1;
SQL

# --- Étape 3 : la "photo" des données existantes
# Le binlog ne donne que les NOUVEAUTÉS. Les données déjà présentes sur le master,
# le replica doit les recevoir une fois par une copie (dump).
#   --single-transaction : photo prise d'un coup, sans bloquer le master
#   --source-data=1      : écrit "au dos de la photo" la position exacte du binlog,
#                          sous la forme :
#        CHANGE REPLICATION SOURCE TO SOURCE_LOG_FILE='binlog.xxx', SOURCE_LOG_POS=yyy;
#                          Tout ce qui est avant cette position est déjà dans la photo ;
#                          le replica lira le binlog à partir de là
#                          (trop tôt = doublons, trop tard = changements manqués).
#   --routines --triggers --events : copie aussi procédures, triggers et événements
# Le dump passe PAR le Messager : mysql_dev -> /tmp/dump.sql (chez le Messager) -> replica.
# Master et replica ne se parlent pas encore directement à ce moment-là.
echo "3) Copie des données du master ($DATABASES)..."
MYSQL_PWD="$MASTER_ROOT_PASSWORD" mysqldump -h "$MASTER_HOST" -uroot \
  --source-data=1 --single-transaction --routines --triggers --events \
  --databases $DATABASES > /tmp/dump.sql
replica < /tmp/dump.sql

# --- Étape 4 : démarrage + lecture seule
# START REPLICA déclenche les deux ouvriers internes de MySQL (pas dans notre code) :
#   - ouvrier IO  : se connecte au master avec la clé replicator, reste connecté en
#                   permanence, reçoit chaque nouveauté du binlog et la copie dans le relay-log
#   - ouvrier SQL : lit le relay-log et rejoue chaque changement sur les tables du replica
# Le replica retient sa position : s'il est coupé (redémarrage, réseau), il reprend
# exactement là où il s'était arrêté.
# super_read_only = le "serment" : personne, même root, ne peut écrire sur le replica.
# Seule la réplication y écrit. PERSIST = conservé après redémarrage.
echo "4) Démarrage de la réplication + lecture seule..."
replica -e "START REPLICA; SET PERSIST read_only=ON; SET PERSIST super_read_only=ON;"

# --- Rapport final (visible avec : docker compose logs replica-setup)
# Replica_IO_Running: Yes   -> l'ouvrier IO travaille
# Replica_SQL_Running: Yes  -> l'ouvrier SQL travaille
# Last_IO_Error / Last_SQL_Error -> la raison si un ouvrier est tombé
# (plus tard : Seconds_Behind_Source = 0 veut dire que le replica est à jour)
sleep 3
echo "--- Statut ---"
replica -e "SHOW REPLICA STATUS\G" | grep -E "Source_Host|Source_Log_File|Replica_IO_Running:|Replica_SQL_Running:|Last_.*Error:"
