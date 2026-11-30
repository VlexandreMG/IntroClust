# Lancer le replica (mysql_dev doit déjà tourner)
docker compose up -d

# Voir ce qu'a fait le setup
docker compose logs replica-setup

# Vérifier la réplication (IO et SQL doivent être "Yes")
docker exec mysql_dev_replica mysql -uroot -proot -e "SHOW REPLICA STATUS\G" | grep -E "Running|Error"

# Écrire sur le master (remplacer MDP_MASTER)
docker exec mysql_dev mysql -uroot -pMDP_MASTER -e "CREATE TABLE test_db.t(id INT); INSERT INTO test_db.t VALUES (1);"

# Lire sur le replica
docker exec mysql_dev_replica mysql -uroot -proot -e "SELECT * FROM test_db.t;"

# Écrire sur le replica : doit échouer (super_read_only)
docker exec mysql_dev_replica mysql -uroot -proot -e "INSERT INTO test_db.t VALUES (2);"

# Entrée replica
docker exec -it mysql_dev_replica mysql -uroot -proot
