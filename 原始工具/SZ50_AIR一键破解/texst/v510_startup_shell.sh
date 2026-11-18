#!/bin/sh

# sh v510_startup_shell.sh
# bin 文件不能加后缀，相关目录不能删除
# `` 获取执行命令的结果

# find .tar ?
filepre="V510-"
# 执行文件目录
binpre="/mnt/data/fy"   
# 用户配置目录      
cfgpre="/mnt/data/fy"
logpre="/mnt/data/fy/log"
logfile=$cfgpre/log/fylog
md5file=$cfgpre/md5
dumpfile=$cfgpre/dumplog
stuckfile=$cfgpre/stucklog
comcfg=$cfgpre/config/commoncfg
rbtigrt=$cfgpre/rbtigrt
powerofffile=$cfgpre"/poweroff"

tmpdir="/tmp/fy/syslog/"
crashfile="/tmp/fy/appcrash"

# dir exist
if [ ! -d $cfgpre ]
then
    mkdir $cfgpre
fi
if [ ! -d $logpre ]
then
    mkdir $logpre
fi
if [ ! -d $tmpdir ]
then
    mkdir $tmpdir
fi

# file exist
if [ ! -e $logfile ]
then
    touch $logfile
fi
echo -e " \n $(date) SHELL | ... fyapp startup ... \n " >> $logfile

# delay start fyapp until ofonod/connmand init done
waitnum=0
while true
do
    pid1=`pidof ofonod`
    pid2=`pidof sprdrild`
    echo "$(date) SHELL | $0 : ofonod's pid=$pid1, sprdrild's pid=$pid2 \n" >> $logfile
    if [ ! -n "$pid1" ] || [ ! -n "$pid2" ] 
    then
        echo "$(date) SHELL | $0 : waiting for ofonod/sprdrild... sleep 1s retry...\n" >> $logfile
        let waitnum++
        sleep 1

    else
        echo "$(date) SHELL | $0 : ofonod/sprdrild is already start...sleep 5s start fyapp\n" >> $logfile
        sleep 5
        break
    fi
done

# Check whether the process is running to prevent multiple processes from running at the same time
pid=`ps|grep fyapp|grep -v grep|sed -n 1p|awk '{print $1}'`
if [ "-$pid" != "-" ]
then
    echo -e "$(date) SHELL | fyapp is alredy running, exit ..." >> $logfile
    exit 0
fi

echo -e "$(date) SHELL | ---------- free ----------" >> $logfile
free >> $logfile
echo -e "$(date) SHELL | ---------- df ----------" >> $logfile
df >> $logfile
echo -e "$(date) SHELL | ---------- ps ----------" >> $logfile
ps >> $logfile
echo -e "$(date)  SHELL | ---------- ifconfig ----------" >> $logfile
ifconfig >> $logfile
echo -e "$(date) SHELL | ---------- fyapp ----------" >> $logfile

# Check the version number of fyapp
packname=`ls $binpre | grep 'fyapp'`
if [ "-$packname" != "-" ]
then
    locsvn=`$binpre/fyapp -v`
    binsvn=`/usr/bin/fyapp -v`
    echo -e "$(date) SHELL | fyapp ver: loc svn ($locsvn) - bin svn ($binsvn) ..." >> $logfile

    if [ $binsvn -gt $locsvn ]
    then
        echo -e "$(date) SHELL | delete /mnt/data/fy/fyapp ..." >> $logfile
        rm $binpre/fyapp
    fi
fi

# Check whether the bin file exists and whether bin md5 matches
packname=`ls $binpre | grep 'fyapp'`
if [ "-$packname" == "-" ]
then
   cp -f /usr/bin/fyapp $binpre/
   # 3957463c8f8b2ffb95ad4b779fa47fda  /mnt/data/fy/fyapp
   locmd5=`md5sum $binpre/fyapp | awk '{print $1}'`
   binmd5=`md5sum /usr/bin/fyapp | awk '{print $1}'`
   echo -e "$(date) SHELL | fyapp file md5: $locmd5 - $binmd5 ..." >> $logfile
   if [ "-$locmd5" != "-$binmd5" ]
   then
       rm $binpre/fyapp
       echo -e "$(date) SHELL | fyapp bin file cp err ($locmd5)-($binmd5), reboot..." >> $logfile
       sleep 1
       reboot &
       exit 1
   fi
   echo $locmd5 > $md5file
   echo -e "$(date) SHELL | fyapp bin file cp ($locmd5) success..." >> $logfile
else
   filemd5=`cat $md5file | awk '{print $1}'`
   locmd5=`md5sum $binpre/fyapp | awk '{print $1}'`
   binmd5=`md5sum /usr/bin/fyapp | awk '{print $1}'`
   echo -e "$(date) SHELL | fyapp md5 file($filemd5) - loc($locmd5) - bin($binmd5)..." >> $logfile
   # 3957463c8f8b2ffb95ad4b779fa47fda - 3957463c8f8b2ffb95ad4b779fa47fda
   # If the md5 check fails, the file is considered damaged and copied again
   if [ "-$filemd5" != "-$locmd5" ]
   then
       rm $binpre/fyapp
       cp -f /usr/bin/fyapp $binpre/
       locmd5=`md5sum $binpre/fyapp | awk '{print $1}'`
       if [ "-$locmd5" != "-$binmd5" ]
       then
           rm $binpre/fyapp
           echo -e "$(date) SHELL | fyapp bin file md5 err, cp err ($locmd5)-($binmd5), reboot..." >> $logfile
           sleep 1
           reboot &
           exit 1
       fi
       echo $locmd5 > $md5file
       echo -e "$(date) SHELL | fyapp bin file md5 err, cp ($locmd5) success ..." >> $logfile
   fi
fi

rbtigrtval=`cat $rbtigrt`
echo -e "$(date) SHELL | reboot ignore: ($rbtigrtval)..." >> $logfile
# check fyapp is exist
packname=`ls /usr/bin | grep 'fyapp'`
echo -e "$(date) SHELL | /usr/bin/fyapp bin name: $packname" >> $logfile
if [ "-$packname" == "-" ]
then
    echo -e "$(date) SHELL | /usr/bin/fyapp bin file does not exist..." >> $logfile
    exit 1
fi
packname=`ls $binpre | grep 'fyapp'`
echo -e "$(date) SHELL | $binpre/fyapp bin name: $packname" >> $logfile
if [ "-$packname" == "-" ]
then
    echo -e "$(date) SHELL | $binpre/fyapp bin file does not exist..." >> $logfile
    exit 1
fi

if [ -e $comcfg ]
then
lvlcfg=`cat $comcfg | grep 'cfg_common_dbglog_lvl'`
lvl=${lvlcfg:0-1:1}
    # coredump file
    if [ "-$lvl" == "-0" ]
    then
        ulimit -c 0
        echo -e "$(date) SHELL | common dbg lvl close" >> $logfile
    else
        ulimit -c unlimited
        echo -e "$(date) SHELL | common dbg lvl open" >> $logfile
    fi
fi

# run fyapp
echo -e "$(date) SHELL | start fyapp bin $binpre/$packname ..." >> $logfile
sleep 2
$binpre/fyapp &
# /usr/bin/$packname &

# fyapp process
echo -e "$(date) SHELL | check fyapp process ..." >> $logfile
pidnum=0
stucknum=0
while true
do
    sleep 5
    # Checks whether the process exists
    pid=`ps|grep fyapp|grep -v grep|sed -n 1p|awk '{print $1}'`
    if [ "-$pid" == "-" ]
    then
        echo -e "\n$(date) SHELL | fyapp not running, reboot immediately!\n" >> $logfile
        sync
        reboot
        exit 1
    fi	
: <<'NULL'
        let pidnum++

        if [ $pidnum -eq 1 ]
        then
            echo -e "\n$(date) SHELL | check fyapp process not exit, backup /mnt/data \n" >> $logfile
            ps >> $logfile
            tar zcvf $tmpdir/syslog.tar.gz /mnt/data/
        fi

        if [ "-$rbtigrtval" != "-1" ]
        then
            
            # If the shell process persists after the restart, an incorrect diagnosis may occur
            poweroffval=`cat $powerofffile`
            # poweroff
            if [ $poweroffval -eq 1 ]
            then
                echo -e "\n$(date) SHELL | fyapp poweroff ...\n" >> $logfile
                poweroff &
                exit 1
            # reboot
            elif [ $poweroffval -eq 2 ]
            then
                echo -e "\n$(date) SHELL | fyapp reboot ...\n" >> $logfile
                #reboot &
                exit 1
            fi

            echo '110|DEV_CRASH' > $dumpfile 

            # reboot
            if [ $pidnum -gt 1 ]
            then
                echo -e "\n$(date) SHELL | check fyapp process not exit($pidnum), reboot ...\n" >> $logfile
                #reboot -f
                exit 1
            fi

            # restart fyapp
            echo -e "\n$(date) SHELL | check fyapp process not exit($pidnum), restart ...\n" >> $logfile
			PID=$(fuser 9090/udp 2>/dev/null)
			if [ -n "$PID" ]; then
                 echo "port:9090 $PID is use, killing..." >> $logfile
                 kill -9 $PID
                 while fuser 9090/udp >/dev/null 2>&1; do
                       	echo "Waiting for port 9090 to be released..." >> $logfile
                      	sleep 1
               	done
			else
				echo "9090 is free" >> $logfile
			fi
            sleep 5			
            #$binpre/fyapp &
            echo $pidnum > $crashfile

        else

            # mifi 灯效
            echo none > /sys/class/leds/lte_red/trigger
            echo none > /sys/class/leds/lte_green/trigger
            echo none > /sys/class/leds/nr_red/trigger
            echo none > /sys/class/leds/nr_green/trigger
            echo none > /sys/class/leds/vbat_red/trigger
            echo none > /sys/class/leds/vbat_green/trigger
            echo none > /sys/class/leds/wifi_red/trigger
            echo none > /sys/class/leds/wifi_green/trigger
            echo 255 > /sys/class/leds/wifi_red/brightness
            echo 255 > /sys/class/leds/wifi_green/brightness
            echo 255 > /sys/class/leds/vbat_red/brightness
            echo 255 > /sys/class/leds/vbat_green/brightness
            echo 255 > /sys/class/leds/lte_red/brightness
            echo 255 > /sys/class/leds/lte_green/brightness
            echo 255 > /sys/class/leds/nr_red/brightness
            echo 255 > /sys/class/leds/nr_green/brightness
            # cpe 灯效
            echo none > /sys/class/leds/red_led/trigger
            echo none > /sys/class/leds/blue_led/trigger
            echo none > /sys/class/leds/green_led/trigger
            echo 0 > /sys/class/leds/blue_led/brightness
            echo 255 > /sys/class/leds/red_led/brightness
            echo 255 > /sys/class/leds/green_led/brightness

        fi
    fi
    # Checks whether the process is stuck
    val=`cat $stuckfile`
    if [ "-$val" == "-2" ]
    then
        stucknum=0
    elif [ "-$val" == "-1" ]
    then 
        stucknum=0
        echo 0 > $stuckfile
    else 
        let stucknum++
        
        echo -e "\n$(date) SHELL | check fyapp process stuck($val)($stucknum)...\n" >> $logfile
        if [ "-$rbtigrtval" != "-1" ]
        then

            poweroffval=`cat $powerofffile`
            # poweroff
            if [ $poweroffval -eq 1 ]
            then
                echo -e "\n$(date) SHELL | fyapp poweroff ...\n" >> $logfile
                poweroff &
                exit 1
            # reboot
            elif [ $poweroffval -eq 2 ]
            then
                echo -e "\n$(date) SHELL | fyapp reboot ...\n" >> $logfile
                #reboot &
                exit 1
            fi

            if [ $stucknum -eq 5 ]
            then
                ps >> $logfile
                df >> $logfile
            fi

            # restart
            if [ $stucknum -eq 7 ]
            then
                echo '111|MAIN_THRD_STUCK' > $dumpfile
                echo -e "\n$(date) SHELL | check fyapp process stuck($stucknum), restart ...\n" >> $logfile
                pkill 'fyapp'
				PID=$(fuser 9090/udp 2>/dev/null)
				if [ -n "$PID" ]; then
                 	echo "port:9090 $PID is use, killing..." >> $logfile
                 	kill -9 $PID
                 	while fuser 9090/udp >/dev/null 2>&1; do
                       		echo "Waiting for port 9090 to be released..." >> $logfile
                      		sleep 1
               		done
				else
					echo "9090 is free" >> $logfile
				fi
                sleep 5				
                #$binpre/fyapp &
            fi

            if [ $stucknum -gt 10 ]
            then 
                echo '111|MAIN_THRD_STUCK' > $dumpfile
                echo -e "\n$(date) SHELL | check fyapp process stuck, >>> reboot -f <<<\n" >> $logfile
                #reboot -f &
                exit 1
            fi

        else
        
            if [ $stucknum -gt 10 ]
            then
                echo '111|MAIN_THRD_STUCK' > $dumpfile
                # mifi 灯效
                echo none > /sys/class/leds/lte_red/trigger
                echo none > /sys/class/leds/lte_green/trigger
                echo none > /sys/class/leds/nr_red/trigger
                echo none > /sys/class/leds/nr_green/trigger
                echo none > /sys/class/leds/vbat_red/trigger
                echo none > /sys/class/leds/vbat_green/trigger
                echo none > /sys/class/leds/wifi_red/trigger
                echo none > /sys/class/leds/wifi_green/trigger
                echo 255 > /sys/class/leds/wifi_red/brightness
                echo 255 > /sys/class/leds/wifi_green/brightness
                echo 255 > /sys/class/leds/vbat_red/brightness
                echo 255 > /sys/class/leds/vbat_green/brightness
                echo 255 > /sys/class/leds/lte_red/brightness
                echo 255 > /sys/class/leds/lte_green/brightness
                echo 255 > /sys/class/leds/nr_red/brightness
                echo 255 > /sys/class/leds/nr_green/brightness
                # cpe 灯效
                echo none > /sys/class/leds/red_led/trigger
                echo none > /sys/class/leds/blue_led/trigger
                echo none > /sys/class/leds/green_led/trigger
                echo 0 > /sys/class/leds/blue_led/brightness
                echo 255 > /sys/class/leds/red_led/brightness
                echo 255 > /sys/class/leds/green_led/brightness
            fi
        fi
    fi
NULL
done  

echo -e "$(date) SHELL | exit fyapp shell ..." >> $logfile
exit 1