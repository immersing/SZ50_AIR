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
	"domain:baidu.com", "domain:bdstatic.com", "domain:baidupcs.com", "domain:hao123.com", "domain:bcebos.com", "domain:baidubce.com",
	"domain:sohu.com", "domain:sina.com.cn", "domain:sina.com", "domain:weibo.com", "domain:weibocdn.com", "domain:sinaimg.cn",
	"domain:163.com", "domain:126.net", "domain:126.com", "domain:netease.com", "domain:ydstatic.com", "domain:music.163.com",
	// Tencent & WeChat
	"domain:qq.com", "domain:tencent.com", "domain:weixin.com", "domain:wechat.com", "domain:weixinbridge.com", "domain:servicewechat.com",
	"domain:qpic.cn", "domain:qzone.com", "domain:gtimg.com", "domain:gtimg.cn", "domain:qlogo.cn", "domain:myqcloud.com", "domain:tencent-cloud.com", "domain:tencentcloud.com",
	"domain:tenpay.com", "domain:myapp.com", "domain:url.cn", "domain:dnspod.cn", "domain:doh.pub",
	// Search & Portals extra CDN
	"domain:bdimg.com", "domain:bceimg.com",
	// Alibaba, Taobao, Goofish, Alipay, Amap & Quark
	"domain:alipay.com", "domain:alipayobjects.com", "domain:antgroup.com", "domain:taobao.com", "domain:tbcdn.cn", "domain:taobaocdn.com", "domain:mmcdn.cn", "domain:tbcache.com", "domain:tmall.com",
	"domain:goofish.com", "domain:aliapp.org", "domain:uczzd.cn", "domain:cdngslb.com",
	"domain:aliyun.com", "domain:alicdn.com", "domain:alikunlun.com", "domain:kunlun.com", "domain:kunlunar.com", "domain:kunluncan.com", "domain:kunlungr.com", "domain:kunlunhuf.com", "domain:kunlunpi.com", "domain:kunlunsl.com", "domain:alidns.com",
	"domain:alibaba.com", "domain:1688.com", "domain:dingtalk.com", "domain:cainiao.com", "domain:ele.me",
	"domain:amap.com", "domain:autonavi.com", "domain:uc.cn", "domain:ucweb.com", "domain:quark.cn", "domain:alipan.com", "domain:aliyundrive.com",
	"domain:mmstat.com", "domain:tanx.com", "domain:fliggy.com",
	// ByteDance & Douyin
	"domain:bytedance.com", "domain:douyin.com", "domain:douyincdn.com", "domain:douyinpic.com", "domain:douyinvod.com",
	"domain:tiktokcdn.com", "domain:snssdk.com", "domain:pstatp.com", "domain:toutiao.com", "domain:ixigua.com", "domain:feishu.cn",
	"domain:byteimg.com", "domain:bytednsdoc.com", "domain:bytegoofy.com", "domain:bytefcdn.com", "domain:byted-static.com", "domain:amemv.com", "domain:zjcdn.com", "domain:volccdn.com", "domain:volces.com",
	// E-commerce, Local Life & Travel
	"domain:jd.com", "domain:360buyimg.com", "domain:jdpay.com", "domain:jcloud.com", "domain:jdcloud.com",
	"domain:pinduoduo.com", "domain:yangkeduo.com", "domain:pddpic.com",
	"domain:meituan.com", "domain:dianping.com", "domain:meituan.net", "domain:sankuai.com", "domain:dpfile.com",
	"domain:suning.com", "domain:vip.com", "domain:12306.cn", "domain:ctrip.com", "domain:qunar.com", "domain:xiaojukeji.com", "domain:didiglobal.com",
	// Social, Content, Video & Community
	"domain:xiaohongshu.com", "domain:xhscdn.com", "domain:fengkongcloud.com",
	"domain:bilibili.com", "domain:bilivideo.com", "domain:bilivideo.net", "domain:bilivideo.cn", "domain:hdslb.com", "domain:hdslb.net", "domain:biliapi.net", "domain:biliapi.com",
	"domain:bilicdn1.com", "domain:bilicdn2.com", "domain:bilicdn3.com", "domain:bilicdn4.com", "domain:bilicdn5.com", "domain:acgvideo.com", "domain:acg.tv", "domain:b23.tv", "domain:biligame.com", "domain:biligame.net",
	"domain:iqiyi.com", "domain:qiyipic.com", "domain:youku.com", "domain:ykimg.com", "domain:kuaishou.com", "domain:gifshow.com", "domain:yximgs.com",
	"domain:mgtv.com", "domain:hunantv.com", "domain:ximalaya.com", "domain:xmcdn.com",
	"domain:zhihu.com", "domain:zhimg.com", "domain:douban.com", "domain:doubanio.com",
	"domain:kugou.com", "domain:kuwo.cn", "domain:douyu.com", "domain:douyucdn.cn", "domain:huya.com", "domain:msstatic.com",
	"domain:csdn.net", "domain:juejin.cn", "domain:gitee.com", "domain:cnblogs.com", "domain:hupu.com", "domain:nga.cn",
	// Domestic AI & Productivity
	"domain:deepseek.com", "domain:moonshot.cn", "domain:doubao.com", "domain:coze.cn", "domain:zhipuai.cn", "domain:bigmodel.cn", "domain:minimaxi.com",
	"domain:wps.cn", "domain:wpscdn.cn", "domain:kdocs.cn",
	// Hardware, Push & App Stores
	"domain:xiaomi.com", "domain:mi.com", "domain:xiaomi.net", "domain:miui.com", "domain:mi-img.com", "domain:xiaomi.cn",
	"domain:huawei.com", "domain:vmall.com", "domain:hihonor.com", "domain:hicloud.com", "domain:huaweicloud.com", "domain:myhuaweicloud.com",
	"domain:oppo.com", "domain:heytapimage.com", "domain:heytapdl.com", "domain:coloros.com",
	"domain:vivo.com", "domain:vivo.com.cn", "domain:oneplus.com", "domain:meizu.com", "domain:flyme.cn",
	// Finance & Payment
	"domain:unionpay.com", "domain:95516.com", "domain:icbc.com.cn", "domain:ccb.com", "domain:abchina.com", "domain:boc.cn", "domain:cmbchina.com", "domain:bankcomm.com", "domain:pingan.com", "domain:eastmoney.com",
	// CDN, Cloud & Security
	"domain:speedtest.cn", "domain:nuaa.edu.cn", "domain:tsinghua.edu.cn", "domain:ustc.edu.cn",
	"domain:upaiyun.com", "domain:upyun.com", "domain:qiniu.com", "domain:qiniucdn.com", "domain:qnssl.com",
	"domain:baishancloud.com", "domain:ksyun.com", "domain:ksyuncs.com", "domain:ctyun.cn",
	"domain:cdnhwc1.com", "domain:cdnhwc2.com", "domain:geetest.com",
	// Apple & Microsoft China endpoints
	"domain:apple.com", "domain:icloud.com", "domain:aaplimg.com", "domain:apple-cloudkit.com", "domain:mzstatic.com",
	"domain:microsoft.com", "domain:windowsupdate.com", "domain:msftconnecttest.com", "domain:azure.cn",
	// Telecom & Operators (CHINANET / Unicom / Mobile)
	"domain:189.cn", "domain:chinatelecom.com.cn", "domain:chinatelecom.cn", "domain:ct10000.com",
	"domain:10010.com", "domain:chinaunicom.com", "domain:chinaunicom.cn", "domain:10010.cn",
	"domain:10086.cn", "domain:chinamobile.com", "domain:chinamobileltd.com",
	// Security & Gov/Edu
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
	"8.129.0.0/16", "8.130.0.0/15", "8.134.0.0/15", "8.136.0.0/14", "8.140.0.0/14",
	"81.68.0.0/14", "129.204.0.0/16", "150.109.0.0/16",
	"49.0.0.0/9", "49.128.0.0/9",
	"58.0.0.0/8", "59.0.0.0/8", "60.0.0.0/8", "61.0.0.0/8",
	"101.0.0.0/8", "106.0.0.0/8",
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

// 常见公共 DoH/DoT 服务域名与 IP：仅在需要管控 IPv6/DNS 策略时阻断下游客户端 443/853 加密绕行，迫使自动静默降级至本地 1054
var dohRejectDomains = []string{
	"dns.alidns.com",
	"doh.pub",
	"dns.pub",
	"doh.360.cn",
	"dns.google",
	"dns.google.com",
	"cloudflare-dns.com",
	"mozilla.cloudflare-dns.com",
	"dns.quad9.net",
	"dns.nextdns.io",
}

var dohRejectIPs = []string{
	"223.5.5.5/32",
	"223.6.6.6/32",
	"119.29.29.29/32",
	"1.12.12.12/32",
	"120.53.53.53/32",
	"8.8.8.8/32",
	"8.8.4.4/32",
	"1.1.1.1/32",
	"1.0.0.1/32",
	"9.9.9.9/32",
}
