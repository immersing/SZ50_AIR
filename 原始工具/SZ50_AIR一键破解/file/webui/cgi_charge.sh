#!/bin/bash
# 流量监控自动检测脚本（每60秒执行一次）


# 主检测函数
cgi_charge() {
    # 读取当前电池状态
    capacity_now=$(cat /sys/class/power_supply/battery/capacity 2>/dev/null)
    status_now=$(cat /sys/class/power_supply/battery/status 2>/dev/null)
    
    # 检查是否启用了自动充电控制
    charge_auto=$(sed -n 's/^charge_auto=\(.*\)/\1/p' "./traffic.ini" 2>/dev/null)
    charge_max=$(sed -n 's/^charge_max=\(.*\)/\1/p' "./traffic.ini" 2>/dev/null)
    charge_min=$(sed -n 's/^charge_min=\(.*\)/\1/p' "./traffic.ini" 2>/dev/null)
    
    # 验证配置值
    if [ -z "$charge_auto" ] || [ -z "$charge_max" ] || [ -z "$charge_min" ] || \
       [ -z "$capacity_now" ] || ! [[ "$capacity_now" =~ ^[0-9]+$ ]]; then
        echo "[$(date +%Y-%m-%d\ %H:%M:%S)] 电池状态检测失败或配置不完整"
        return
    fi
    
    # 只有启用自动控制时才执行
    if [ "$charge_auto" -eq 1 ]; then
        # 检查是否需要停止充电（电量≥最大值）
        if [ "$capacity_now" -ge "$charge_max" ]; then
            if [ "$status_now" != "Not charging" ] && [ "$status_now" != "Full" ]; then
                echo 1 > /sys/class/power_supply/battery/charger.0/stop_charge 2>/dev/null
                echo "电池电量${capacity_now}% ≥ ${charge_max}%，已停止充电"
            fi
        # 检查是否需要开始充电（电量≤最小值）
        elif [ "$capacity_now" -le "$charge_min" ]; then
            if [ "$status_now" != "Charging" ]; then
                echo 0 > /sys/class/power_supply/battery/charger.0/stop_charge 2>/dev/null
                echo "电池电量${capacity_now}% ≤ ${charge_min}%，已开始充电"
            fi
        fi
    fi

}

if [ -f /tmp/cgi_charge ]; then
    exit
else
    echo 1 > /tmp/cgi_charge
fi 

cd /webui
while true; do
    #读取自动充电控制限制设置状态
    setcd=$(sed -n 's/^charge_auto=\(.*\)/\1/p' ./traffic.ini 2>/dev/null)
    if [ "$setcd" = "0" ]; then
        echo 自动控制已禁用，退出脚本
        exit
    elif [ "$setcd" = "1" ]; then
        echo 自动控制已启用，开始循环
    fi 

    cgi_charge
    sleep 30
done
