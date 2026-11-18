#!/bin/sh

CHARGE_PATH="/sys/class/power_supply/sgm4154x-charger/constant_charge_current"
STOP_CHARGE_PATH="/sys/class/power_supply/battery/charger.0/stop_charge"
CONFIG_FILE="/webui/traffic.ini"

cgi_charge() {
    capacity_now=$(cat /sys/class/power_supply/battery/capacity 2>/dev/null)
    status_now=$(cat /sys/class/power_supply/battery/status 2>/dev/null)

    charge_auto=$(sed -n 's/^charge_auto=\(.*\)/\1/p' "$CONFIG_FILE" 2>/dev/null)
    charge_max=$(sed -n 's/^charge_max=\(.*\)/\1/p' "$CONFIG_FILE" 2>/dev/null)
    charge_min=$(sed -n 's/^charge_min=\(.*\)/\1/p' "$CONFIG_FILE" 2>/dev/null)

    if [ -z "$charge_auto" ] || [ -z "$charge_max" ] || [ -z "$charge_min" ] || \
       [ -z "$capacity_now" ] || ! [ "$capacity_now" -ge 0 ] 2>/dev/null; then
        return
    fi

    if [ "$charge_auto" -eq 1 ]; then
        if [ "$capacity_now" -le "$charge_min" ]; then
            if [ "$status_now" != "Charging" ]; then
                echo 0 > "$STOP_CHARGE_PATH" 2>/dev/null
                echo 960000 > "$CHARGE_PATH" 2>/dev/null
            fi
        elif [ "$capacity_now" -ge "$charge_max" ]; then
            if [ "$status_now" != "Not charging" ] && [ "$status_now" != "Full" ]; then
                echo 1 > "$STOP_CHARGE_PATH" 2>/dev/null
                echo 0 > "$CHARGE_PATH" 2>/dev/null
            fi
        fi
    fi
}

if [ -f /tmp/cgi_charge.pid ]; then
    oldpid=$(cat /tmp/cgi_charge.pid)
    if [ -d "/proc/$oldpid" ]; then
        exit
    fi
fi
echo $$ > /tmp/cgi_charge.pid

cd /webui
while true; do
    setcd=$(sed -n 's/^charge_auto=\(.*\)/\1/p' "$CONFIG_FILE" 2>/dev/null)
    if [ "$setcd" = "0" ]; then
        echo 0 > "$STOP_CHARGE_PATH" 2>/dev/null
        echo 960000 > "$CHARGE_PATH" 2>/dev/null
        rm -f /tmp/cgi_charge.pid
        exit
    fi

    cgi_charge
    sleep 30
done
