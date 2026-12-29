#!/bin/bash
set -eu
# Compose 仅接受字母数字密码，限制插入到 SQL 的字符。
[[ "$TF_READER_PASSWORD" =~ ^[a-zA-Z0-9]{16,64}$ ]] || exit 1
MYSQL_PWD="$MYSQL_ROOT_PASSWORD" mysql -uroot <<SQL
CREATE USER 'forge_reader'@'%' IDENTIFIED BY '$TF_READER_PASSWORD';
GRANT SELECT ON testforge.* TO 'forge_reader'@'%';
SQL
