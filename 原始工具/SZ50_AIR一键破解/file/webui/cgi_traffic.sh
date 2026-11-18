#!/bin/bash


# 单位转换函数：提取数值并转换为GiB（兼容MiB和GiB）
extract_gb_value() {
    echo "$1" | awk '{
        if ($2 == "MiB") 
            printf "%.2f", $1/1024;        # MiB转GiB
        else if ($2 == "GiB") 
            printf "%.2f", $1;             # 已经是GiB
        else if ($2 == "KiB") 
            printf "%.2f", $1/1024/1024;   # KiB转GiB
        else if ($2 == "TiB") 
            printf "%.2f", $1*1024;        # TiB转GiB    
        else 
            printf "%.2f", $1              # 无单位情况
    }'
}

# 主检测函数
check_traffic() {
    TODAY=$(date +%Y-%m-%d)
    CURRENT_MONTH=$(date +%Y-%m)

    # 提取当月流量数据
    month_data=$(./vnstat -m -i sipa_eth0 | awk -v month="$CURRENT_MONTH" '$0 ~ month {
        gsub(/\|/, " ");
        gsub(/  +/, " ");
        print $0
    }')

    if [ -z "$month_data" ]; then
        month_result="未找到 $CURRENT_MONTH 的流量数据"
        total_month_value=0
    else
        rx_month=$(echo "$month_data" | awk '{print $2, $3}')
        tx_month=$(echo "$month_data" | awk '{print $4, $5}')
        total_month=$(echo "$month_data" | awk '{print $6, $7}')
        month_result="当月统计：下载：$rx_month 上传：$tx_month 总量：$total_month"
        
        # 提取纯数值用于比较（单位自动转换）
        total_month_value=$(extract_gb_value "$total_month")
    fi

    # 读取设置的限制流量（假设数值已经是GiB，无单位）
    xianzhi=$(sed -n 's/^liuliang=\(.*\)/\1/p' /webui/traffic.ini 2>/dev/null)
    if [ -z "$xianzhi" ]; then
        xianzhi_result="未限制"
        compare_result=""
    else
        xianzhi_result="限制值：${xianzhi} GiB"
        
        # 对比当月总量是否超过限制（使用awk进行数值比较）
        compare_result=$(awk -v total="$total_month_value" -v limit="$xianzhi" '
        BEGIN {
            if (total > limit) {
                printf "警告：当月流量已超过限制！(使用 %.2f GiB / 限制 %s GiB)\n", total, limit;
                # 触发标志设置为1表示需要执行操作
                print "1";
            }
            else {
                remaining = limit - total;
                percentage = (total/limit)*100;
                printf "当月用量：%.2f%% (剩余 %.2f GiB)\n", percentage, remaining;
                # 触发标志设置为0表示不需要执行操作
                print "0";
            }
        }')
        
        # 分离输出结果和触发标志
        result_text=$(echo "$compare_result" | head -n 1)
        trigger_flag=$(echo "$compare_result" | tail -n 1)
        
        # 检查是否需要执行操作
        if [ "$trigger_flag" -eq 1 ]; then
            # 读取飞行模式设置
            fx=$(sed -n 's/^feixing=\(.*\)/\1/p' /webui/traffic.ini 2>/dev/null)
            
            if [ "$fx" -eq 1 ]; then
                # 执行关闭网络操作
                ./atcmd at+cfun=0
                result_text="$result_text\n已自动关闭网络连接（飞行模式已启用）"
            fi
        fi
        
        compare_result="$result_text"
    fi


#守护进程
    if ! pgrep -f "vnstatd" >/dev/null; then
        ./vnstatd -d & #未运行，开始唤起
    else
        echo vnstatd运行中...
    fi
}

if [ -f /tmp/cgi_traffic ]; then
    exit
else
    echo 1 > /tmp/cgi_traffic
fi 


# 无限循环执行（每60秒一次）
while true; do
    #读取流量限制设置状态
    setfx=$(sed -n 's/^feixing=\(.*\)/\1/p' /webui/traffic.ini 2>/dev/null)
    if [ "$setfx" = "0" ]; then
        echo 流量限制：已禁用
        exit
    elif [ "$setfx" = "1" ]; then
        echo 流量限制：已启用
    fi 

    check_traffic
    sleep 60
done
