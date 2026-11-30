#!/bin/bash
# Branche mysql_dev_replica sur mysql_dev (réplication par fichier binlog + position, sans GTID)
set -euo pipefail

MASTER_HOST="mysql_dev"
REPLICA_HOST="mysql-replica"

master()  { MYSQL_PWD="$MASTER_ROOT_PASSWORD" mysql -h "$MASTER_HOST"  -uroot "$@"; }
replica() { MYSQL_PWD="$MYSQL_ROOT_PASSWORD"  mysql -h "$REPLICA_HOST" -uroot "$@"; }

echo "Attente du master et du replica..."
until master  -e "SELECT 1" >/dev/null 2>&1; do sleep 2; done
until replica -e "SELECT 1" >/dev/null 2>&1; do sleep 2; done

# Déjà configuré lors d'un précédent lancement : on relance simplement
if [ -n "$(replica -N -e 'SHOW REPLICA STATUS')" ]; then
  echo "Réplication déjà configurée."
  replica -e "START REPLICA;"
  exit 0
fi

echo "1) Création du compte replicator sur le master..."
master <<SQL
CREATE USER IF NOT EXISTS 'replicator'@'%' IDENTIFIED BY '${REPLICATION_PASSWORD}';
GRANT REPLICATION SLAVE ON *.* TO 'replicator'@'%';
SQL

echo "2) Indique au replica qui est son master..."
# (à faire AVANT le chargement du dump : changer SOURCE_HOST efface fichier/position)
replica <<SQL
CHANGE REPLICATION SOURCE TO
  SOURCE_HOST='${MASTER_HOST}',
  SOURCE_PORT=3306,
  SOURCE_USER='replicator',
  SOURCE_PASSWORD='${REPLICATION_PASSWORD}',
  GET_SOURCE_PUBLIC_KEY=1;
SQL

echo "3) Copie des données du master ($DATABASES)..."
# --source-data=1 ajoute dans le dump la ligne
#   CHANGE REPLICATION SOURCE TO SOURCE_LOG_FILE='binlog.xxx', SOURCE_LOG_POS=yyy;
# = le point exact du binlog où le replica doit reprendre.
MYSQL_PWD="$MASTER_ROOT_PASSWORD" mysqldump -h "$MASTER_HOST" -uroot \
  --source-data=1 --single-transaction --routines --triggers --events \
  --databases $DATABASES > /tmp/dump.sql
replica < /tmp/dump.sql

echo "4) Démarrage de la réplication + lecture seule..."
replica -e "START REPLICA; SET PERSIST read_only=ON; SET PERSIST super_read_only=ON;"

sleep 3
echo "--- Statut ---"
replica -e "SHOW REPLICA STATUS\G" | grep -E "Source_Host|Source_Log_File|Replica_IO_Running:|Replica_SQL_Running:|Last_.*Error:"
