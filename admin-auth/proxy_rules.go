package main

// Pre-compiled lightweight China domains and CIDR routing lists.
// Designed specifically for resource-constrained embedded routers (0 disk footprint, zero GeoIP.dat overhead).

var privateCIDRs = []string{
	"0.0.0.0/8",
	"10.0.0.0/8",
	"100.64.0.0/10",
	"127.0.0.0/8",
	"169.254.0.0/16",
	"172.16.0.0/12",
	"192.168.0.0/16",
	"224.0.0.0/4",
	"240.0.0.0/4",
	"255.255.255.255/32",
}

var chinaDomains = []string{
	"domain:cn",
	// Search & Portals
	"domain:baidu.com", "domain:bdstatic.com", "domain:baidupcs.com", "domain:hao123.com",
	"domain:sohu.com", "domain:sina.com.cn", "domain:sina.com", "domain:weibo.com", "domain:weibocdn.com",
	"domain:163.com", "domain:126.net", "domain:netease.com", "domain:ydstatic.com",
	// Tencent
	"domain:qq.com", "domain:tencent.com", "domain:weixin.com", "domain:wechat.com",
	"domain:qpic.cn", "domain:qzone.com", "domain:gtimg.com", "domain:myqcloud.com", "domain:tencent-cloud.com",
	// Alibaba & Ant
	"domain:alipay.com", "domain:taobao.com", "domain:tmall.com", "domain:aliyun.com", "domain:alicdn.com",
	"domain:alibaba.com", "domain:1688.com", "domain:dingtalk.com", "domain:cainiao.com", "domain:ele.me",
	// E-commerce & Services
	"domain:jd.com", "domain:360buyimg.com", "domain:jdpay.com", "domain:pinduoduo.com", "domain:yangkeduo.com",
	"domain:meituan.com", "domain:dianping.com", "domain:meituan.net",
	"domain:suning.com", "domain:vip.com",
	// Video & Streaming
	"domain:bilibili.com", "domain:bilivideo.com", "domain:hdslb.com", "domain:biliapi.net",
	"domain:bytedance.com", "domain:douyin.com", "domain:tiktokcdn.com", "domain:snssdk.com",
	"domain:pstatp.com", "domain:toutiao.com", "domain:ixigua.com", "domain:feishu.cn",
	"domain:iqiyi.com", "domain:youku.com", "domain:kuaishou.com", "domain:gifshow.com",
	"domain:mgtv.com", "domain:ximalaya.com", "domain:zhihu.com", "domain:zhimg.com",
	// Hardware & Ecosystem
	"domain:xiaomi.com", "domain:mi.com", "domain:xiaomi.net", "domain:miui.com",
	"domain:huawei.com", "domain:vmall.com", "domain:hihonor.com", "domain:hicloud.com",
	"domain:oppo.com", "domain:vivo.com", "domain:oneplus.com",
	// CDN & Cloud & Speedtest
	"domain:speedtest.cn", "domain:nuaa.edu.cn", "domain:tsinghua.edu.cn", "domain:ustc.edu.cn",
	"domain:upaiyun.com", "domain:qiniu.com", "domain:baishancloud.com",
	// Apple & Microsoft China endpoints
	"domain:apple.com", "domain:icloud.com", "domain:aaplimg.com", "domain:apple-cloudkit.com",
	"domain:microsoft.com", "domain:windowsupdate.com", "domain:msftconnecttest.com", "domain:azure.cn",
	// Telecom & Operators (CHINANET / Unicom / Mobile)
	"domain:189.cn", "domain:chinatelecom.com.cn", "domain:chinatelecom.cn", "domain:ct10000.com",
	"domain:10010.com", "domain:chinaunicom.com", "domain:chinaunicom.cn", "domain:10010.cn",
	"domain:10086.cn", "domain:chinamobile.com", "domain:chinamobileltd.com",
	// Security & Others
	"domain:360.cn", "domain:360.com", "domain:so.com", "domain:gov.cn", "domain:edu.cn",
}

var chinaCIDRs = []string{
	// High-performance aggregated China CIDR prefixes (CHINANET / Unicom / Mobile / Edu / Gov)
	"1.0.1.0/24", "1.0.2.0/23", "1.0.8.0/21", "1.0.32.0/19",
	"1.1.0.0/24", "1.1.2.0/23", "1.1.4.0/22", "1.1.8.0/21", "1.1.16.0/20", "1.1.32.0/19",
	"1.2.0.0/16", "1.3.0.0/16",
	"14.0.0.0/10", "14.64.0.0/10", "14.128.0.0/9",
	"27.0.0.0/9", "27.128.0.0/10", "27.192.0.0/10",
	"36.0.0.0/9", "36.128.0.0/9",
	"39.0.0.0/9", "39.128.0.0/9",
	"42.0.0.0/9", "42.128.0.0/9",
	"43.224.0.0/11", "47.92.0.0/13", "47.100.0.0/14", "47.104.0.0/13",
	"49.0.0.0/9", "49.128.0.0/9",
	"58.0.0.0/8", "59.0.0.0/8", "60.0.0.0/8", "61.0.0.0/8",
	"101.0.0.0/8", "103.0.0.0/8", "106.0.0.0/8",
	"110.0.0.0/8", "111.0.0.0/8", "112.0.0.0/8", "113.0.0.0/8", "114.0.0.0/8",
	"115.0.0.0/8", "116.0.0.0/8", "117.0.0.0/8", "118.0.0.0/8", "119.0.0.0/8",
	"120.0.0.0/8", "121.0.0.0/8", "122.0.0.0/8", "123.0.0.0/8", "124.0.0.0/8", "125.0.0.0/8",
	"139.0.0.0/9", "139.128.0.0/9",
	"140.206.0.0/15", "140.246.0.0/15", "140.249.0.0/16", "140.255.0.0/16",
	"144.12.0.0/14", "144.48.0.0/12", "144.112.0.0/12", "144.252.0.0/14",
	"150.138.0.0/15", "150.242.0.0/15",
	"153.0.0.0/11", "153.32.0.0/11", "153.64.0.0/10", "153.128.0.0/9",
	"157.122.0.0/15", "157.148.0.0/15", "157.255.0.0/16",
	"159.226.0.0/16",
	"163.125.0.0/16", "163.177.0.0/16", "163.204.0.0/14",
	"171.0.0.0/9", "171.128.0.0/9",
	"175.0.0.0/9", "175.128.0.0/9",
	"180.0.0.0/9", "180.128.0.0/9",
	"182.0.0.0/9", "182.128.0.0/9",
	"183.0.0.0/9", "183.128.0.0/9",
	// CHINANET core backbone & national DNS
	"202.96.0.0/12", "202.97.0.0/16", "202.100.0.0/14", "202.104.0.0/13",
	"202.112.0.0/13", "202.120.0.0/13", "202.128.0.0/10", "202.192.0.0/10",
	"210.0.0.0/10", "210.64.0.0/11", "210.96.0.0/11", "210.128.0.0/9",
	"211.0.0.0/9", "211.128.0.0/9",
	"218.0.0.0/8", "219.0.0.0/8", "220.0.0.0/8", "221.0.0.0/8", "222.0.0.0/8",
	"223.0.0.0/9", "223.128.0.0/9",
}
