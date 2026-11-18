#!/bin/sh

v510_startup_id=`ps | grep v510_startup | grep -v "grep" | awk '{print $1}'`
fyapp_id=`ps | grep fyapp | grep -v "grep" | awk '{print $1}'`
echo $v510_startup_id $fyapp_id

for id in $v510_startup_id $fyapp_id
do
    kill -9 $id
    echo "killed $id"
done