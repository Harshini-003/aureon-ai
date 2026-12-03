$ErrorActionPreference = 'Stop'
$identifier = [Guid]::NewGuid().ToString('N').Substring(0, 12)
$container = "aureon-restore-test-$identifier"
$temporaryPassword = [Guid]::NewGuid().ToString('N')
docker run --detach --rm --network none --name $container --env "MYSQL_ROOT_PASSWORD=$temporaryPassword" mysql:8.4 | Out-Null
if ($LASTEXITCODE) { throw 'Unable to start the isolated MySQL test container' }
try {
    $program = @'
set -eu
export MYSQL_PWD="$MYSQL_ROOT_PASSWORD"
for attempt in $(seq 1 35); do
  if mysql --host=127.0.0.1 --user=root -e 'SELECT 1' >/dev/null 2>&1; then break; fi
  sleep 2
done
mysql --host=127.0.0.1 --user=root <<'SQL'
CREATE DATABASE synthetic_source;
CREATE DATABASE synthetic_restore;
CREATE TABLE synthetic_source.document_bodies (id INT PRIMARY KEY, body LONGBLOB NOT NULL);
INSERT INTO synthetic_source.document_bodies VALUES (1, 'Aureon synthetic backup fixture');
SQL
mysqldump --host=127.0.0.1 --user=root --single-transaction --no-tablespaces --hex-blob synthetic_source > /tmp/aureon-backup.sql
mysql --host=127.0.0.1 --user=root synthetic_restore < /tmp/aureon-backup.sql
source=$(mysql --host=127.0.0.1 --user=root -N -e 'SELECT SHA2(body,256) FROM synthetic_source.document_bodies WHERE id=1')
restored=$(mysql --host=127.0.0.1 --user=root -N -e 'SELECT SHA2(body,256) FROM synthetic_restore.document_bodies WHERE id=1')
test -n "$source" && test "$source" = "$restored"
printf '%s\n' 'Synthetic MySQL backup and restore checksum verified.'
'@
    ($program -replace "`r", '') | docker exec -i $container sh -s
    if ($LASTEXITCODE) { throw 'Synthetic restore verification failed' }
} finally {
    docker stop $container | Out-Null
}
