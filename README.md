# 慢屿咖啡 MELLOW COFFEE

《数据库系统原理》期末项目，第 9 题「咖啡厅点单管理系统」。系统使用 Vue 3、TypeScript、Flask、PyMySQL 和 MySQL 8.0。顾客下单后按标准配方扣原料，制作员工推进订单，顾客取餐后可评价。后台提供菜单配方、原料库存、顾客与员工档案、订单评价和经营分析。

一期经营金额为已完成订单的成交金额。订单表保留稳定订单号，便于二期接入模拟支付、退款和日终对账。

## Windows 启动

需要一个可用的 MySQL 8.0 实例、Python 3.9 或更新版本。发布包含前端构建产物。要改前端时，安装 Node.js 22 或更新版本。建议先在演示电脑上完成初始化和首次启动。

1. 打开 PowerShell，进入项目根目录。定位已安装的 `mysql.exe`，以管理员账号初始化一个名为 `mellow_coffee` 的新库。脚本会提示数据库密码。

   ```powershell
   .\scripts\Initialize-Database.ps1 -DatabaseHost 127.0.0.1 -Port 3306 -AdminUsername root
   # 如果 mysql.exe 不在 PATH，追加 -MySqlPath 'C:\你的MySQL目录\bin\mysql.exe'
   ```

   也可以在 Navicat 按顺序运行 `database/schema.sql`、`database/seed.sql`、`database/roles.sql`。初始化脚本遇到同名库会停止。课程用库可放在独立的 MySQL 测试实例上。

2. 在 MySQL 管理连接中建立一个仅供本项目使用的账号，保存 MySQL 生成的随机密码。

   ```sql
   CREATE USER 'mellow_app'@'localhost' IDENTIFIED BY RANDOM PASSWORD;
   GRANT 'mellow_coffee_app' TO 'mellow_app'@'localhost';
   SET DEFAULT ROLE 'mellow_coffee_app' TO 'mellow_app'@'localhost';
   ```

3. 将 `.env.example` 复制为项目根目录里的 `.env`。填入实际的端口和应用数据库凭据。可用 `python -c "import secrets; print(secrets.token_hex(32))"` 生成会话密钥，并将结果填入 `FLASK_SECRET_KEY`。
4. 执行 `.\scripts\start.ps1`，然后打开 [本地演示页面](http://127.0.0.1:5000/)。首次启动根据本机情况安装 Python 依赖。前端构建和依赖准备好后可断开外网答辩。

演示账号密码统一是 `Mellow123!`。

| 账号 | 使用入口 |
|---|---|
| `customer` | 顾客点单、我的订单 |
| `kitchen` | 制作看板 |
| `admin` | 管理后台 |

## 建议演示顺序

1. 顾客提交一单。厨房接单、制作完成、确认取餐。顾客在历史订单中查看并留下评价。
2. 演示缺货回滚。初始数据里原料库的抹茶粉为零。可用答辩提纲中给出的 SQL 调用，确认失败前后的订单、库存和流水。也可以在界面给两款使用牛奶的饮品增加数量，让单品各自需求在库存范围内而整单总量超出，再提交。
3. 管理员查看低库存和热销，查询当天和自选日期范围的员工制作单数。切到库存维护可登记补货。

## 开发与资料

- [数据库设计与数据字典](docs/数据库设计与数据字典.md)
- [评分对照与答辩提纲](docs/评分对照与答辩提纲.md)
- [项目实践报告正文草稿](docs/项目实践报告正文草稿.md)
- [实测记录与运行截图](docs/验证记录.md)
- `database/` 内含 MySQL 建库、演示数据和分角色权限脚本。
- 可以为独立演示库生成经营趋势样本。先运行 `python scripts/generate_history.py --database mellow_coffee --days 14` 预览。确认连接指向演示库后，追加 `--admin-user root --apply` 写入结转历史。
- `scripts/Backup-Restore-Database.ps1` 支持 `-Mode Backup` 和 `-Mode Restore`。指定 `-FilePath`、数据库地址和端口，用空测试实例演练恢复。
- `tests/` 内含使用演示账号的接口冒烟测试。请用独立测试库运行，它会新建订单和评价。
- 修改前端后，在 `frontend` 中执行 `npm ci`、`npm run build`，再重启 Flask。
- 本地商品图和首屏摄影由内置图像生成工具制作。提示词和文件说明见 [图片来源](docs/图片来源.md)。
