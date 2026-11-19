#!/bin/sh
# 从设备侧实测各候选测速源的单连接速度（每个约 20MB，尽量省流量）
export PATH=$PATH:/usr/bin:/bin
echo "== curl 版本 =="
curl --version 2>&1 | head -n 1

test_one() {
  name="$1"; url="$2"; range="$3"
  if [ -n "$range" ]; then
    out=$(curl -s -o /dev/null --max-time 25 -r "$range" \
      -w "%{speed_download} %{time_total} %{time_connect} %{time_starttransfer} %{http_code}" "$url" 2>&1)
  else
    out=$(curl -s -o /dev/null --max-time 25 \
      -w "%{speed_download} %{time_total} %{time_connect} %{time_starttransfer} %{http_code}" "$url" 2>&1)
  fi
  echo "$name|$out"
}

echo "== 开始（约 20MB/个）=="
test_one "南航LibreSpeed" "https://speed.nuaa.edu.cn/backend/garbage.php?ckSize=20" ""
test_one "清华TUNA"       "https://mirrors.tuna.tsinghua.edu.cn/ubuntu-releases/22.04/ubuntu-22.04.5-desktop-amd64.iso" "0-20000000"
test_one "中科大USTC"     "https://mirrors.ustc.edu.cn/ubuntu-releases/22.04/ubuntu-22.04.5-desktop-amd64.iso" "0-20000000"
test_one "阿里云"         "https://mirrors.aliyun.com/ubuntu-releases/22.04/ubuntu-22.04.5-desktop-amd64.iso" "0-20000000"
test_one "腾讯云"         "https://mirrors.cloud.tencent.com/ubuntu-releases/22.04/ubuntu-22.04.5-desktop-amd64.iso" "0-20000000"
test_one "网易163"        "https://mirrors.163.com/ubuntu-releases/22.04/ubuntu-22.04.5-desktop-amd64.iso" "0-20000000"
echo "== 完成 =="
