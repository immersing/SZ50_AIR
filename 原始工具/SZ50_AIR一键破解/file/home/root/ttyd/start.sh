#!/bin/sh

cd /home/root/ttyd/
chmod 755 *
./ttyd -W -p 9998 /home/root/ShellCrash/menu.sh &
./ttyd -W -p 7681 bash &