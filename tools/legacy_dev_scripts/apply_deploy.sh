set -eu
mkdir -p /webui/vendor /home/root/8080/dist /home/root/admin-auth/proxy
cp -p /home/root/admin-auth/devices-stage-20260922-095122/admin-gateway /home/root/admin-auth/admin-gateway
cp -p /home/root/admin-auth/devices-stage-20260922-095122/index.html /webui/index.html
cp -p /home/root/admin-auth/devices-stage-20260922-095122/air-ui.js /webui/air-ui.js
cp -p /home/root/admin-auth/devices-stage-20260922-095122/air-ui.css /webui/air-ui.css
cp -p /home/root/admin-auth/devices-stage-20260922-095122/air-overview.css /webui/air-overview.css
cp -p /home/root/admin-auth/devices-stage-20260922-095122/devices.html /webui/html/devices.html
cp -p /home/root/admin-auth/devices-stage-20260922-095122/air-devices.js /webui/air-devices.js
cp -p /home/root/admin-auth/devices-stage-20260922-095122/air-devices.css /webui/air-devices.css
cp -p /home/root/admin-auth/devices-stage-20260922-095122/monitor.html /webui/html/monitor.html
cp -p /home/root/admin-auth/devices-stage-20260922-095122/air-monitor.js /webui/air-monitor.js
cp -p /home/root/admin-auth/devices-stage-20260922-095122/air-monitor.css /webui/air-monitor.css
cp -p /home/root/admin-auth/devices-stage-20260922-095122/air-share.js /webui/air-share.js
cp -p /home/root/admin-auth/devices-stage-20260922-095122/qrcode.js /webui/vendor/qrcode.js
cp -p /home/root/admin-auth/devices-stage-20260922-095122/qrcode_UTF8.js /webui/vendor/qrcode_UTF8.js
cp -p /home/root/admin-auth/devices-stage-20260922-095122/qrcode-LICENSE /webui/vendor/qrcode-LICENSE
cp -p /home/root/admin-auth/devices-stage-20260922-095122/at-app.js /home/root/8080/dist/js/app.e4a615bb.js
cp -p /home/root/admin-auth/devices-stage-20260922-095122/at-index.html /home/root/8080/dist/index.html
cp -p /home/root/admin-auth/devices-stage-20260922-095122/air-inner.css /webui/air-inner.css
cp -p /home/root/admin-auth/devices-stage-20260922-095122/air-inner.css /home/root/8080/dist/air-inner.css
cp -p /home/root/admin-auth/devices-stage-20260922-095122/air-embed.js /webui/air-embed.js
cp -p /home/root/admin-auth/devices-stage-20260922-095122/air-embed.js /home/root/8080/dist/air-embed.js
cp -p /home/root/admin-auth/devices-stage-20260922-095122/air-overview.js /webui/air-overview.js
cp -p /home/root/admin-auth/devices-stage-20260922-095122/air-trend.js /webui/air-trend.js
cp -p /home/root/admin-auth/devices-stage-20260922-095122/air-trend.css /webui/air-trend.css
cp -p /home/root/admin-auth/devices-stage-20260922-095122/air-signal.js /webui/air-signal.js
cp -p /home/root/admin-auth/devices-stage-20260922-095122/sim.html /webui/html/sim.html
cp -p /home/root/admin-auth/devices-stage-20260922-095122/z50_air_wifi.html /webui/html/z50_air_wifi.html
cp -p /home/root/admin-auth/devices-stage-20260922-095122/liuliang.html /webui/html/liuliang.html
cp -p /home/root/admin-auth/devices-stage-20260922-095122/system.html /webui/html/system.html
cp -p /home/root/admin-auth/devices-stage-20260922-095122/band.html /webui/html/band.html
cp -p /home/root/admin-auth/devices-stage-20260922-095122/air-security.js /webui/air-security.js
cp -p /home/root/admin-auth/devices-stage-20260922-095122/speedtest.html /home/root/8080/dist/speedtest.html
cp -p /home/root/admin-auth/devices-stage-20260922-095122/air-wifi-radar.js /webui/air-wifi-radar.js
cp -p /home/root/admin-auth/devices-stage-20260922-095122/air-wifi-radar.css /webui/air-wifi-radar.css
cp -p /home/root/admin-auth/devices-stage-20260922-095122/air-speedtest.js /home/root/8080/dist/air-speedtest.js
cp -p /home/root/admin-auth/devices-stage-20260922-095122/air-speedtest.css /home/root/8080/dist/air-speedtest.css
cp -p /home/root/admin-auth/devices-stage-20260922-095122/air-at.css /home/root/8080/dist/air-at.css
cp -p /home/root/admin-auth/devices-stage-20260922-095122/proxy_iptables.sh /home/root/admin-auth/proxy_iptables.sh
cp -p /home/root/admin-auth/devices-stage-20260922-095122/proxy.html /webui/html/proxy.html
cp -p /home/root/admin-auth/devices-stage-20260922-095122/air-proxy.js /webui/air-proxy.js
cp -p /home/root/admin-auth/devices-stage-20260922-095122/air-proxy.css /webui/air-proxy.css
cp -p /home/root/admin-auth/devices-stage-20260922-095122/air-charge.js /home/root/8080/dist/air-charge.js
cp -p /home/root/admin-auth/devices-stage-20260922-095122/air-charge.css /home/root/8080/dist/air-charge.css
cp -p /home/root/admin-auth/devices-stage-20260922-095122/air-charge.js /webui/air-charge.js
cp -p /home/root/admin-auth/devices-stage-20260922-095122/air-charge.css /webui/air-charge.css
cp -p /home/root/admin-auth/devices-stage-20260922-095122/charge.html /webui/html/charge.html
cp -p /home/root/admin-auth/devices-stage-20260922-095122/start.sh /home/root/admin-auth/start.sh
chmod 755 /home/root/admin-auth/proxy_iptables.sh
PID=$(cat /var/run/admin-auth.pid)
case "$(tr -d "\000" </proc/$PID/cmdline)" in "/home/root/admin-auth/admin-gateway") kill "$PID";; *) echo "Unexpected gateway PID"; exit 1;; esac
