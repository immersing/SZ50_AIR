# 旧版本回退备份

这两个旧版本已从设备迁移至本目录，压缩包和逐文件 SHA-256 校验通过。设备保留最近版本的回退备份。

需要恢复某个旧版本时，将对应 .tar.gz 通过 ADB 上传到设备 /tmp/，然后在设备执行：

```sh
tar -xzf /tmp/对应备份.tar.gz -C /home/root/admin-auth
/bin/sh /home/root/admin-auth/对应备份目录/rollback.sh
```

恢复前确保设备有足够空间。
