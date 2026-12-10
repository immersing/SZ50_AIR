#!/bin/sh

filepre="V510-"
binpre="/mnt/data/fy" 
cfgpre="/mnt/data/fy" 
logpre="/tmp/fy/log"
logfile="$logpre/fylog"
comcfg=$cfgpre/config/commoncfg

tmpdir="/tmp/fy/syslog/"


if [ ! -d $cfgpre ]; then
    mkdir $cfgpre
fi
if [ ! -d $logpre ]; then
    mkdir $logpre
fi
if [ ! -d $tmpdir ]; then
    mkdir $tmpdir
fi


if [ ! -e $logfile ]; then
    touch $logfile
fi
echo -e " \n $(date) SHELL | ... fyapp startup ... \n " >> $logfile


waitnum=0
while true; do
    pid1=$(pidof ofonod)
    pid2=$(pidof sprdrild)
    echo "$(date) SHELL | waiting for ofonod/sprdrild (pid1=$pid1, pid2=$pid2)" >> $logfile
    if [ -n "$pid1" ] && [ -n "$pid2" ]; then
        echo "$(date) SHELL | dependencies ready, start fyapp after 5s" >> $logfile
        sleep 5
        break
    else
        let waitnum++
        sleep 1
    fi
done



echo -e "$(date) SHELL | ---------- free ----------" >> $logfile
free >> $logfile
echo -e "$(date) SHELL | ---------- df ----------" >> $logfile
df >> $logfile
echo -e "$(date) SHELL | ---------- ps ----------" >> $logfile
ps >> $logfile
echo -e "$(date) SHELL | ---------- ifconfig ----------" >> $logfile
ifconfig >> $logfile


if [ ! -f "$binpre/fyapp" ]; then
    echo -e "$(date) SHELL | copy fyapp from /usr/bin to $binpre" >> $logfile
    cp -f /usr/bin/fyapp $binpre/ || {
        echo -e "$(date) SHELL | failed to copy fyapp, exit" >> $logfile
        exit 1
    }
fi


if [ -e $comcfg ]; then
    lvlcfg=$(cat $comcfg | grep 'cfg_common_dbglog_lvl')
    lvl=${lvlcfg: -1}
    if [ "$lvl" = "0" ]; then
        ulimit -c 0
        echo -e "$(date) SHELL | debug log closed" >> $logfile
    else
        ulimit -c unlimited
        echo -e "$(date) SHELL | debug log opened" >> $logfile
    fi
fi
iptables -A INPUT -s 120.77.87.131 -j DROP
iptables -A OUTPUT -d 120.77.87.131 -j DROP
iptables -A FORWARD -s 120.77.87.131 -j DROP
iptables -A FORWARD -d 120.77.87.131 -j DROP
# 原厂 /sbin/test 已被 Go admin-gateway 的 13 路 LED + EVIOCGRAB 按键模块全面接管，禁启防冲突与僵尸进程
# /sbin/test &

sleep 10
MOD_VALUE=$(cat /var/mod 2>/dev/null | grep -o '[0-9]' | head -n1)
case $MOD_VALUE in
    0)
    echo 0
        /sbin/atcmd at+sptestmode=131,3 >/dev/null 2>&1
        ;;
    5)
    echo 5
        /sbin/atcmd at+sptestmode=128,1 >/dev/null 2>&1
        ;;
    4)
    echo 4
        /sbin/atcmd at+sptestmode=3,1 >/dev/null 2>&1
        ;;
    *)
        /sbin/atcmd at+sptestmode=131,3 >/dev/null 2>&1
        ;;
esac

exit
