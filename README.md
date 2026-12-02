# 泊旗 · 帆布训练色旗信号覆写核验

西港纪念馆的四名志愿者用模拟旗卡做图案排序教学。纸本课程能记颜色和图章，却常遗漏布面覆盖，以及台前看到次序与教案不同的问题。本 API 结合人工图案表的词袋分类和实际摆位的几何叠盖，保存两次范例和教员见证。旗卡分前后两层叠挂，两侧从同一标记端读出的次序可能不同，各侧都要通过判读并由两位教员分侧签收才封存。旗序和类别均为虚拟课堂内容。

## 启动

```sh
cp .env.example .env
docker compose up -d --build --wait
docker compose exec -T backend python -m scripts.seed_demo
curl -fsS http://127.0.0.1:18502/health
curl -fsS http://127.0.0.1:18502/openapi.json
```

网关、后端、PostgreSQL 为 18502、19502、18002，Redis 保存 Worker 心跳。端口、数据库口令、JWT 与 seed 在环境文件配置。backend/domain 是业务，backend/migrations 为关系和约束，重复 seed 不改摆位和见证历史。宿主设置 DATABASE_URL、REDIS_URL、JWT_SECRET、PROJECT_ID，运行 uvicorn main:app 和 python -m core.queue_worker。许可见 LICENSE。

| 账号 | 演示密码 | 职责 |
|---|---|---|
| admin | admin-hexin-demo | 建课程现场 |
| operator | operator-hexin-demo | 摆卡、更换位置、后台判读 |
| teacher | teacher-hexin-demo | 见证一侧可见顺序 |
| mentor | mentor-hexin-demo | 见证另一侧可见顺序 |
| viewer | viewer-hexin-demo | 查课程牌、分类和被退回的摆放 |

用 POST /auth/login 获取 Bearer 凭证。角色在 core/access.py 与迁移 001/040，旗色、图章和类别见 catalog.py 与迁移 010/020，分层摆位、两侧判读与分侧见证见 arrangements.py、evidence.py、witnesses.py 与迁移 020/030/040。

## 教室剧本

1. 12:30 GET /decks/DECK-C26 查七枚课程卡。GET /teaching-cues 查看三类各四份手写参考。
2. 12:40 POST /scenes/SCENE-F02/arrangements 填 placements，每项有 flag_code、left_cm、right_cm、layer（front/back，同层不得相交）。将 FLAG-A1 摆前层 0–22，FLAG-T1 摆后层 10–36，FLAG-A2 摆前层 40–62。
3. 12:45 POST /scenes/SCENE-F02/reading，查 GET /jobs/{id}。两侧从同一标记端读：台前见 FLAG-A1、FLAG-T1、FLAG-A2；台后 FLAG-A1 被遮去 12/22，露出不足一半而略过，只见 FLAG-T1、FLAG-A2。两侧各至少两旗且类别 entry 过 0.75 门槛，进入待见证。
4. 12:50 teacher 向 POST /scenes/SCENE-F02/witness 提交最新 turn_id、side=front 和三枚旗序；mentor 提交 side=back 和两枚旗序。颠倒次序、同一教员签两侧、沿用旧 turn_id 都会拒绝，补签重试不重复记签。两侧齐签后该版封存。
5. 13:00 封存后摆位锁住，再 POST /arrangements 退回 409。改挂与封存同时提交时，先入账者生效：改挂先入则见证须重审，封存先入则摆位锁定。
6. 13:10 未封存的版可以改挂。改挂后旧判读作废须重跑 reading；某一侧可见旗序没变的见证可沿用（记 carried_from 出处），变过的一侧须重签。
7. 13:20 GET /scenes/SCENE-F02 查每版摆位层级、两侧判读、封存旗序和两份见证的教员与出处。

## 分类

将每枚旗的色、图案、序号以及相邻色对编码成离散词频，DictVectorizer 输入加权平滑参数 0.65 的多项式朴素贝叶斯。置信度要求 0.75。叠盖按层计算：观者同层的旗完整可见，对层的旗被本层区间覆盖，露出总宽不足一半的旗从该侧次序中略过。每侧可见序列独立分类，两侧各至少两旗且都过门槛才进入待见证；两位教员在独立阅读后分别提交一侧的全顺序，齐签即封存。
