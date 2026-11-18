#!/bin/sh
printf "Content-Type: application/json; charset=utf-8\r\n"
printf "Cache-Control: no-cache, no-store, must-revalidate\r\n\r\n"

INI_FILE="/mnt/data/usbenum.ini"
[ ! -f "$INI_FILE" ] && INI_FILE="/etc/usbenum/usbenum.ini"

# 解析当前配置
get_cur_mode() {
    vcn=$(/usr/bin/rwini.sh "$INI_FILE" property virtualcn 2>/dev/null)
    case "$vcn" in
        1) echo "ecm" ;;
        2) echo "ncm" ;;
        *) echo "rndis" ;;
    esac
}

# 处理查询
if [ "$REQUEST_METHOD" = "GET" ] || [ "$QUERY_STRING" = "action=get" ]; then
    cur=$(get_cur_mode)
    vcn=$(/usr/bin/rwini.sh "$INI_FILE" property virtualcn 2>/dev/null)
    [ -z "$vcn" ] && vcn="0"
    printf '{"status":"success","mode":"%s","virtualcn":"%s"}\n' "$cur" "$vcn"
    exit 0
fi

# 处理 POST 请求
if [ "$REQUEST_METHOD" = "POST" ]; then
    read -r POST_DATA
    # 提取 mode 参数 (支持 mode=xxx 或 {"mode":"xxx"})
    target=$(echo "$POST_DATA" | grep -o 'mode=[^&]*' | cut -d= -f2)
    if [ -z "$target" ]; then
        target=$(echo "$POST_DATA" | grep -o '"mode"[ ]*:[ ]*"[^"]*"' | sed 's/.*"mode"[ ]*:[ ]*"\([^"]*\)".*/\1/')
    fi

    # 规范化目标模式
    target_cmd=""
    target_mode=""
    case "$target" in
        ecm|1)
            target_cmd="mode1"
            target_mode="ecm"
            ;;
        ncm|2)
            target_cmd="mode2"
            target_mode="ncm"
            ;;
        rndis|0|*)
            target_cmd="mode0"
            target_mode="rndis"
            ;;
    esac

    cur=$(get_cur_mode)
    if [ "$cur" = "$target_mode" ]; then
        printf '{"status":"success","mode":"%s","message":"当前已是该模式","changed":false}\n' "$target_mode"
        exit 0
    fi

    # 异步延时1秒执行 usbenum.sh 重新枚举 USB，确保 HTTP 响应完整送达客户端
    nohup /bin/sh -c "sleep 1; /usr/bin/usbenum.sh $target_cmd" >/dev/null 2>&1 &

    printf '{"status":"success","mode":"%s","message":"已切换至 %s 模式，USB 正在重新枚举","changed":true}\n' "$target_mode" "$target_mode"
    exit 0
fi

printf '{"status":"error","message":"Invalid request"}\n'
