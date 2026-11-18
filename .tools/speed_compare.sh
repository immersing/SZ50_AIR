#!/bin/sh
# 关键对比：HTTPS vs HTTP、单连接 vs 4 并发（全部针对同一节点，减少变量）
echo "== 1) 南航 HTTPS 单连接 20MB =="
curl -s -o /dev/null --max-time 30 -w "speed=%{speed_download} t=%{time_total} conn=%{time_connect} tls=%{time_appconnect} code=%{http_code}\n" \
  "https://speed.nuaa.edu.cn/backend/garbage.php?ckSize=20&r=$RANDOM"

echo "== 2) 南航 HTTP 单连接 20MB =="
curl -s -o /dev/null --max-time 30 -w "speed=%{speed_download} t=%{time_total} conn=%{time_connect} tls=%{time_appconnect} code=%{http_code}\n" \
  "http://speed.nuaa.edu.cn/backend/garbage.php?ckSize=20&r=$RANDOM"

echo "== 3) 南航 HTTP 4 并发（各 10MB）=="
i=1
while [ $i -le 4 ]; do
  ( curl -s -o /dev/null --max-time 30 -w "%{speed_download}\n" \
      "http://speed.nuaa.edu.cn/backend/garbage.php?ckSize=10&r=$RANDOM$i" > /tmp/sp_http_$i.txt ) &
  i=$((i+1))
done
wait
cat /tmp/sp_http_*.txt

echo "== 4) 南航 HTTPS 4 并发（各 10MB）=="
i=1
while [ $i -le 4 ]; do
  ( curl -s -o /dev/null --max-time 30 -w "%{speed_download}\n" \
      "https://speed.nuaa.edu.cn/backend/garbage.php?ckSize=10&r=$RANDOM$i" > /tmp/sp_https_$i.txt ) &
  i=$((i+1))
done
wait
cat /tmp/sp_https_*.txt

echo "== 5) 清华镜像 HTTP 单连接 20MB（对比另一个源）=="
curl -s -L -o /dev/null --max-time 30 -r 0-20000000 \
  -w "speed=%{speed_download} t=%{time_total} conn=%{time_connect} dns=%{time_namelookup} code=%{http_code}\n" \
  "http://mirrors.tuna.tsinghua.edu.cn/ubuntu-releases/22.04/ubuntu-22.04.5-desktop-amd64.iso"

echo "== 完成 =="
