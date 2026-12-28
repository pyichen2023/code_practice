# -*- coding: utf-8 -*-
"""
东方风弹幕射击游戏 —— 用 Python + pygame 从零手写

运行：
    cd ~/桌面/game
    .venv/bin/python touhou.py

操作：
    方向键（或 WASD）  移动
    Z                  射击（按住连发）
    X                  灵击 / 炸弹（清屏 + 无敌 + 伤害）
    Shift              低速移动（显示判定点与擦弹圈）
    P                  暂停 / 继续
    R                  重新开始
    Esc                退出

代码按「手把手」的顺序分成了 5 步，搜索 “第 N 步” 可以快速跳到对应章节：
    第 1 步  窗口、游戏循环、星空背景、自机移动
    第 2 步  自机射击、敌机、碰撞、得分
    第 3 步  弹幕系统（自机狙 / 环形 / 螺旋）、判定、擦弹、残机、灵击
    第 4 步  道具掉落、火力升级、HUD、Boss 血条
    第 5 步  关卡脚本、多阶段 Boss、标题 / 暂停 / 结算、音效与特效
"""

import array
import math
import random

import pygame

# ================================================================
# 第 1 步：全局配置 —— 窗口大小、颜色、状态
# ================================================================
WIDTH, HEIGHT = 480, 640          # 竖版弹幕游戏，480x640 正好一屏
FPS = 60                          # 逻辑全部按「帧」计算，60 帧 = 1 秒
TITLE = "东方星屑祭 ~ Starfall Danmaku"

# 游戏区域（四周留 10 像素画边框，子弹会被裁剪在这个矩形里）
FIELD = pygame.Rect(10, 10, WIDTH - 20, HEIGHT - 20)

# 弹幕配色表：名字 -> RGB
COLORS = {
    "red": (255, 77, 109),
    "pink": (255, 138, 216),
    "blue": (90, 200, 250),
    "cyan": (127, 255, 255),
    "yellow": (255, 224, 102),
    "green": (125, 255, 154),
    "purple": (179, 136, 255),
    "orange": (255, 166, 77),
    "white": (255, 255, 255),
}

# 游戏状态
STATE_TITLE, STATE_PLAY, STATE_PAUSE, STATE_GAMEOVER, STATE_CLEAR = range(5)

# 子机（Option）随火力变化的站位偏移
OPTION_POS = {
    0: [],
    1: [(0, -22)],
    2: [(-20, 8), (20, 8)],
    3: [(-20, 8), (20, 8), (0, 22)],
    4: [(-20, 8), (20, 8), (-32, 22), (32, 22)],
}


# ================================================================
# 工具函数：中文字体、音效合成、贴图生成
# ================================================================
_font_cache = {}
_font_path = None


def get_font(size, bold=False):
    """加载支持中文的字体并缓存（Noto Sans CJK / 文泉驿 / 微软雅黑 ...）"""
    key = (size, bold)
    if key in _font_cache:
        return _font_cache[key]
    global _font_path
    if _font_path is None:
        _font_path = pygame.font.match_font(
            "notosanscjksc,notosanscjk,wenquanyimicrohei,droidsansfallback,"
            "simhei,microsoftyahei,pingfangsc,arialunicodems"
        ) or ""
    font = pygame.font.Font(_font_path or None, size)
    font.set_bold(bold)
    _font_cache[key] = font
    return font


class Sfx:
    """用纯 Python 合成 8-bit 风格音效，不需要任何音频文件"""

    SR = 22050  # 采样率

    def __init__(self):
        self.ok = False
        self.sounds = {}
        if pygame.mixer.get_init() is None:
            return  # 没有声卡（或音频初始化失败）就静音运行
        try:
            self.sounds = {
                "shoot": self._make(self._tone(880, 520, 0.05, "square", 4), 0.06),
                "option": self._make(self._tone(1320, 880, 0.04, "sine", 5), 0.07),
                "graze": self._make(self._tone(1760, 1760, 0.03, "sine", 6), 0.08),
                "item": self._make(self._tone(660, 1320, 0.08, "sine", 3), 0.14),
                "power": self._make(self._tone(520, 1560, 0.14, "square", 2.5), 0.10),
                "enemy_down": self._make(self._noise(0.12, 9), 0.16),
                "death": self._make(self._tone(520, 60, 0.45, "saw", 3.5), 0.22),
                "bomb": self._make(self._noise(0.5, 4), 0.28),
                "phase": self._make(self._tone(440, 880, 0.3, "sine", 1.5), 0.18),
                "boss_down": self._make(self._noise(0.8, 3), 0.30),
            }
            self.ok = True
        except pygame.error:
            self.ok = False

    def play(self, name):
        if self.ok:
            snd = self.sounds.get(name)
            if snd is not None:
                snd.play()

    def _tone(self, f0, f1, dur, wave="sine", decay=5.0):
        """生成一段从 f0 滑到 f1 的衰减音"""
        n = int(self.SR * dur)
        out = []
        phase = 0.0
        for i in range(n):
            t = i / n
            freq = f0 + (f1 - f0) * t
            phase += math.tau * freq / self.SR
            if wave == "square":
                s = 1.0 if math.sin(phase) >= 0 else -1.0
            elif wave == "saw":
                s = (phase / math.tau % 1.0) * 2 - 1
            else:
                s = math.sin(phase)
            out.append(s * math.exp(-decay * t))
        return out

    def _noise(self, dur, decay=6.0):
        n = int(self.SR * dur)
        return [random.uniform(-1, 1) * math.exp(-decay * i / n) for i in range(n)]

    def _make(self, samples, volume):
        buf = array.array(
            "h", (int(max(-1.0, min(1.0, s)) * 32767 * volume) for s in samples)
        )
        return pygame.mixer.Sound(buffer=buf.tobytes())


# ---------- 贴图缓存：所有子弹 / 妖精 / 道具都用代码画出来，再缓存复用 ----------
_sprite_cache = {}
_rot_cache = {}
_glow_cache = {}
_item_cache = {}


def star_points(cx, cy, r_out, r_in, n=5, rot=-math.pi / 2):
    """五角星的顶点列表"""
    pts = []
    for i in range(n * 2):
        r = r_out if i % 2 == 0 else r_in
        a = rot + i * math.pi / n
        pts.append((cx + math.cos(a) * r, cy + math.sin(a) * r))
    return pts


def bullet_sprite(color_name, shape, radius):
    """生成一颗子弹的贴图（长条形状默认朝右 +x 方向），结果会缓存"""
    key = (color_name, shape, radius)
    surf = _sprite_cache.get(key)
    if surf is not None:
        return surf
    color = COLORS[color_name]

    if shape in ("orb", "big"):
        pad = 7 if shape == "orb" else 10
        size = 2 * (radius + pad)
        surf = pygame.Surface((size, size), pygame.SRCALPHA)
        c = size // 2
        # 外发光：从大到小一圈圈画，越靠内越亮
        for i in range(pad, 0, -1):
            a = int(80 * (1 - i / pad) ** 1.5)
            pygame.draw.circle(surf, (*color, a), (c, c), radius + i)
        pygame.draw.circle(surf, (*color, 255), (c, c), radius)
        hi = tuple(int(v + (255 - v) * 0.45) for v in color)
        pygame.draw.circle(surf, (*hi, 255), (c, c), max(1, int(radius * 0.72)))
        pygame.draw.circle(surf, (255, 255, 255, 255), (c, c), max(1, int(radius * 0.42)))
        if shape == "big":
            pygame.draw.circle(surf, (*color, 255), (c, c), radius, 2)
            pygame.draw.circle(surf, (255, 255, 255, 150), (c, c), int(radius * 0.62), 1)

    elif shape == "rice":  # 米弹：椭圆
        half_len = int(radius * 1.9)
        half_wid = max(2, int(radius * 0.85))
        size = 2 * (half_len + 6)
        surf = pygame.Surface((size, size), pygame.SRCALPHA)
        c = size // 2
        for i in range(6, 0, -1):
            a = int(80 * (1 - i / 6) ** 1.5)
            rect = pygame.Rect(0, 0, 2 * (half_len + i), 2 * (half_wid + i))
            rect.center = (c, c)
            pygame.draw.ellipse(surf, (*color, a), rect)
        rect = pygame.Rect(0, 0, 2 * half_len, 2 * half_wid)
        rect.center = (c, c)
        pygame.draw.ellipse(surf, (*color, 255), rect)
        rect = pygame.Rect(0, 0, int(2 * half_len * 0.72), int(2 * half_wid * 0.55))
        rect.center = (c, c)
        pygame.draw.ellipse(surf, (255, 255, 255, 255), rect)

    elif shape == "arrow":  # 札弹 / 针弹：尖头风筝形
        half_len = int(radius * 2.2)
        half_wid = max(2, int(radius * 0.9))
        size = 2 * (half_len + 5)
        surf = pygame.Surface((size, size), pygame.SRCALPHA)
        c = size // 2
        for i in range(5, 0, -1):
            a = int(80 * (1 - i / 5) ** 1.5)
            pts = [
                (c + half_len + i, c), (c, c + half_wid + i),
                (c - half_len * 0.6 - i, c), (c, c - half_wid - i),
            ]
            pygame.draw.polygon(surf, (*color, a), pts)
        pts = [(c + half_len, c), (c, c + half_wid), (c - half_len * 0.6, c), (c, c - half_wid)]
        pygame.draw.polygon(surf, (*color, 255), pts)
        pts = [
            (c + half_len * 0.55, c), (c, c + half_wid * 0.45),
            (c - half_len * 0.2, c), (c, c - half_wid * 0.45),
        ]
        pygame.draw.polygon(surf, (255, 255, 255, 255), pts)

    else:  # star：星形弹
        r_out = radius * 1.6
        r_in = radius * 0.7
        size = int(2 * (r_out + 6))
        surf = pygame.Surface((size, size), pygame.SRCALPHA)
        c = size // 2
        for i in range(6, 0, -1):
            a = int(70 * (1 - i / 6) ** 1.5)
            pygame.draw.polygon(surf, (*color, a), star_points(c, c, r_out + i, r_in + i * 0.5))
        pygame.draw.polygon(surf, (*color, 255), star_points(c, c, r_out, r_in))
        pygame.draw.polygon(surf, (255, 255, 255, 255), star_points(c, c, r_out * 0.55, r_in * 0.55))

    _sprite_cache[key] = surf
    return surf


def rotated_sprite(color_name, shape, radius, angle):
    """把朝右的贴图旋转到 angle 方向（按整数角度缓存，避免每帧重复旋转）"""
    deg = int(math.degrees(angle)) % 360
    key = (color_name, shape, radius, deg)
    surf = _rot_cache.get(key)
    if surf is None:
        surf = pygame.transform.rotate(bullet_sprite(color_name, shape, radius), -deg)
        _rot_cache[key] = surf
    return surf


def glow_sprite(color_name, radius):
    """一团柔和的光晕（Boss 背后的氛围光）"""
    key = (color_name, radius)
    surf = _glow_cache.get(key)
    if surf is not None:
        return surf
    color = COLORS[color_name]
    surf = pygame.Surface((radius * 2, radius * 2), pygame.SRCALPHA)
    steps = 12
    for i in range(steps, 0, -1):
        a = int(52 * (1 - i / steps) ** 1.6)
        pygame.draw.circle(surf, (*color, a), (radius, radius), radius * i // steps)
    _glow_cache[key] = surf
    return surf


def fairy_sprite(color_name, radius):
    """妖精贴图：彩色身体 + 白脸 + 半透明翅膀"""
    key = ("fairy", color_name, radius)
    surf = _sprite_cache.get(key)
    if surf is not None:
        return surf
    radius = int(radius)
    size = int(radius * 3.6)
    surf = pygame.Surface((size, size), pygame.SRCALPHA)
    c = size // 2
    color = COLORS[color_name]
    # 翅膀
    for sign in (-1, 1):
        wing = pygame.Rect(0, 0, int(radius * 1.6), int(radius * 0.95))
        wing.center = (c + sign * int(radius * 0.95), c - int(radius * 0.25))
        pygame.draw.ellipse(surf, (200, 220, 255, 80), wing)
        pygame.draw.ellipse(surf, (*color, 130), wing, 1)
    # 身体
    pygame.draw.circle(surf, (*color, 255), (c, c), radius)
    pygame.draw.circle(surf, (255, 255, 255, 235), (c, c), max(2, int(radius * 0.55)))
    # 眼睛
    eye_r = max(1, int(radius * 0.11))
    for sign in (-1, 1):
        pygame.draw.circle(
            surf, (40, 40, 80, 255),
            (c + sign * int(radius * 0.2), c - int(radius * 0.05)), eye_r,
        )
    # 头顶小蝴蝶结
    bow = (*color, 255)
    pygame.draw.polygon(surf, bow, [(c - radius * 0.55, c - radius * 0.85),
                                    (c, c - radius * 0.65), (c - radius * 0.5, c - radius * 0.45)])
    pygame.draw.polygon(surf, bow, [(c + radius * 0.55, c - radius * 0.85),
                                    (c, c - radius * 0.65), (c + radius * 0.5, c - radius * 0.45)])
    _sprite_cache[key] = surf
    return surf


def item_sprite(kind):
    """道具贴图：P = 火力道具（红），点 = 得分道具（蓝）"""
    surf = _item_cache.get(kind)
    if surf is not None:
        return surf
    size = 26
    surf = pygame.Surface((size, size), pygame.SRCALPHA)
    if kind == "power":
        color, ch = (255, 70, 100), "P"
    else:
        color, ch = (80, 160, 255), "点"
    pygame.draw.rect(surf, (*color, 255), (2, 2, size - 4, size - 4), border_radius=6)
    pygame.draw.rect(surf, (255, 255, 255, 255), (2, 2, size - 4, size - 4), 2, border_radius=6)
    txt = get_font(14, True).render(ch, True, (255, 255, 255))
    surf.blit(txt, (size // 2 - txt.get_width() // 2, size // 2 - txt.get_height() // 2 - 1))
    _item_cache[kind] = surf
    return surf


_graze_ring = None


def graze_ring_sprite(radius):
    """低速时显示的擦弹范围圈"""
    global _graze_ring
    if _graze_ring is None:
        size = radius * 2 + 4
        _graze_ring = pygame.Surface((size, size), pygame.SRCALPHA)
        pygame.draw.circle(_graze_ring, (255, 120, 160, 120), (size // 2, size // 2), radius, 1)
    return _graze_ring


def make_background():
    """预渲染背景：竖直渐变 + 淡淡的星云"""
    surf = pygame.Surface((WIDTH, HEIGHT))
    top = (10, 8, 32)
    bottom = (26, 15, 56)
    for y in range(HEIGHT):
        t = y / (HEIGHT - 1)
        col = (
            int(top[0] + (bottom[0] - top[0]) * t),
            int(top[1] + (bottom[1] - top[1]) * t),
            int(top[2] + (bottom[2] - top[2]) * t),
        )
        pygame.draw.line(surf, col, (0, y), (WIDTH, y))
    for _ in range(12):
        r = random.randint(60, 130)
        x = random.randint(0, WIDTH)
        y = random.randint(0, HEIGHT)
        neb = pygame.Surface((r * 2, r * 2), pygame.SRCALPHA)
        for k in range(8, 0, -1):
            a = int(16 * (1 - k / 8) ** 1.5)
            pygame.draw.circle(neb, (110, 80, 190, a), (r, r), r * k // 8)
        surf.blit(neb, (x - r, y - r))
    return surf


def make_stars():
    """三层视差的滚动星空"""
    stars = []
    for _ in range(110):
        layer = random.choice([0, 1, 2])
        stars.append({
            "x": random.uniform(0, WIDTH),
            "y": random.uniform(0, HEIGHT),
            "speed": [0.5, 1.1, 2.2][layer] + random.uniform(0, 0.3),
            "size": [1, 1, 2][layer],
            "bright": [90, 150, 230][layer] + random.randint(-20, 25),
        })
    return stars


# ================================================================
# 第 2 步 & 第 3 步：游戏对象（子弹、道具、粒子、敌机、Boss、自机）
# ================================================================
class EBullet:
    """敌弹：直线飞行的圆形判定体"""

    __slots__ = ("x", "y", "vx", "vy", "angle", "speed", "radius",
                 "color", "shape", "grazed", "alive", "age")

    def __init__(self, x, y, angle, speed, color, shape, radius):
        self.x, self.y = x, y
        self.angle = angle
        self.speed = speed
        self.vx = math.cos(angle) * speed
        self.vy = math.sin(angle) * speed
        self.color = color
        self.shape = shape
        self.radius = radius
        self.grazed = False
        self.alive = True
        self.age = 0

    def update(self):
        self.x += self.vx
        self.y += self.vy
        self.age += 1
        if self.x < -30 or self.x > WIDTH + 30 or self.y < -40 or self.y > HEIGHT + 30:
            self.alive = False


class PShot:
    """自机子弹：kind == "main" 直线向上，kind == "option" 自动追踪最近敌人"""

    __slots__ = ("x", "y", "vx", "vy", "speed", "damage", "radius", "kind", "alive")

    def __init__(self, x, y, angle, speed, damage, radius, kind):
        self.x, self.y = x, y
        self.speed = speed
        self.vx = math.cos(angle) * speed
        self.vy = math.sin(angle) * speed
        self.damage = damage
        self.radius = radius
        self.kind = kind
        self.alive = True

    def update(self, game):
        if self.kind == "option":
            # 追踪弹：每帧朝最近的敌人转一点弯（限制转向速度，弹道才好看）
            target = game.nearest_enemy(self.x, self.y)
            cur = math.atan2(self.vy, self.vx)
            if target is not None:
                want = math.atan2(target.y - self.y, target.x - self.x)
                diff = (want - cur + math.pi) % math.tau - math.pi
                cur += max(-0.18, min(0.18, diff))
            self.vx = math.cos(cur) * self.speed
            self.vy = math.sin(cur) * self.speed
        self.x += self.vx
        self.y += self.vy
        if self.y < -30 or self.x < -30 or self.x > WIDTH + 30 or self.y > HEIGHT + 30:
            self.alive = False


class Item:
    """道具：power 加火力，point 加分数"""

    __slots__ = ("x", "y", "kind", "vx", "vy", "age", "alive")

    def __init__(self, x, y, kind):
        self.x = x + random.uniform(-6, 6)
        self.y = y
        self.kind = kind
        self.vx = random.uniform(-1.0, 1.0)
        self.vy = -random.uniform(1.5, 2.5)   # 先向上弹一下再落下
        self.age = 0
        self.alive = True


class Particle:
    """爆炸 / 擦弹粒子"""

    __slots__ = ("x", "y", "vx", "vy", "life", "max_life", "radius", "color")

    def __init__(self, x, y, vx, vy, life, radius, color):
        self.x, self.y, self.vx, self.vy = x, y, vx, vy
        self.life = life
        self.max_life = life
        self.radius = radius
        self.color = color

    def update(self):
        self.x += self.vx
        self.y += self.vy
        self.vx *= 0.96
        self.vy = self.vy * 0.96 + 0.04
        self.life -= 1


class Enemy:
    """普通敌机：行为完全由生成器脚本 gen 决定（每帧 next 一次）"""

    def __init__(self, game, x, y, hp, radius, color, gen,
                 drops=None, is_boss=False, score_value=300):
        self.game = game
        self.x, self.y = x, y
        self.hp = hp
        self.max_hp = hp
        self.radius = radius
        self.color = color
        self.gen = gen
        self.drops = drops or {}
        self.is_boss = is_boss
        self.score_value = score_value
        self.alive = True
        self.t = 0
        self.hit_flash = 0
        self.invuln = 0

    def update(self):
        self.t += 1
        if self.hit_flash > 0:
            self.hit_flash -= 1
        try:
            next(self.gen)
        except StopIteration:
            self.alive = False  # 脚本跑完 = 飞离屏幕


class Boss(Enemy):
    """Boss：拥有多个阶段（符卡），每阶段有独立血量、时限和弹幕脚本"""

    def __init__(self, game, phases):
        super().__init__(game, WIDTH // 2, -70, 1, 28, "purple", None,
                         drops={"power": 3, "point": 6}, is_boss=True, score_value=0)
        self.phases = phases  # [(名字, 血量, 时限秒, 弹幕脚本, 颜色), ...]
        self.phase_index = 0
        self.phase_name, self.max_hp, time_limit, script_func, self.color = phases[0]
        self.hp = self.max_hp
        self.time_left = time_limit * FPS
        self.gen = script_func(self, game)
        self.invuln = 90          # 入场 / 换阶段时的无敌时间
        self.defeated = False

    def update(self):
        self.t += 1
        if self.hit_flash > 0:
            self.hit_flash -= 1
        if self.invuln > 0:
            # 入场 / 转场：滑回屏幕上方中央，不攻击
            self.invuln -= 1
            self.x += (WIDTH / 2 - self.x) * 0.06
            self.y += (130 - self.y) * 0.06
            return
        self.time_left -= 1
        try:
            next(self.gen)
        except StopIteration:
            self.end_phase()
            return
        if self.hp <= 0 or self.time_left <= 0:
            self.end_phase()

    def end_phase(self):
        game = self.game
        hp_down = self.hp <= 0
        game.clear_bullets(give_score=True)   # 阶段结束：消掉满屏弹幕
        game.flash = 0.6
        game.shake = 14
        for _ in range(3):
            game.items.append(Item(self.x + random.uniform(-30, 30), self.y, "power"))
        for _ in range(6):
            game.items.append(Item(self.x + random.uniform(-40, 40), self.y, "point"))
        if hp_down:
            game.score += 10000               # 击破奖励（拖到超时没有）

        self.phase_index += 1
        if self.phase_index >= len(self.phases):
            # 所有阶段打完，Boss 击破
            self.defeated = True
            self.alive = False
            game.sfx.play("boss_down")
            game.spawn_explosion(self.x, self.y, "yellow", 46)
            game.on_boss_defeated()
            return

        self.phase_name, self.max_hp, time_limit, script_func, self.color = \
            self.phases[self.phase_index]
        self.hp = self.max_hp
        self.time_left = time_limit * FPS
        self.gen = script_func(self, game)
        self.invuln = 45
        game.sfx.play("phase")
        game.flash = 0.35


class Player:
    """自机：移动、射击、火力、残机、灵击"""

    def __init__(self):
        self.x = WIDTH // 2
        self.y = HEIGHT - 90
        self.speed = 4.4          # 普通移动速度
        self.focus_speed = 2.0    # 按住 Shift 的低速
        self.hitbox = 3.5         # 判定点半径（比看上去小得多，弹幕游戏的核心）
        self.graze_radius = 26    # 擦弹判定半径
        self.lives = 3            # 残机
        self.bombs = 3            # 灵击
        self.power = 0            # 火力 0~4，决定子机数量
        self.max_power = 4
        self.invincible = 0       # 无敌帧
        self.shoot_timer = 0
        self.option_timer = 0
        self.focus = False

    def update(self, game):
        # ---- 移动 ----
        dx = dy = 0
        if game.held(pygame.K_LEFT) or game.held(pygame.K_a):
            dx -= 1
        if game.held(pygame.K_RIGHT) or game.held(pygame.K_d):
            dx += 1
        if game.held(pygame.K_UP) or game.held(pygame.K_w):
            dy -= 1
        if game.held(pygame.K_DOWN) or game.held(pygame.K_s):
            dy += 1
        self.focus = game.held(pygame.K_LSHIFT) or game.held(pygame.K_RSHIFT)
        speed = self.focus_speed if self.focus else self.speed
        if dx and dy:                       # 斜向移动不能更快
            dx *= 0.7071
            dy *= 0.7071
        self.x = max(FIELD.left + 14, min(FIELD.right - 14, self.x + dx * speed))
        self.y = max(FIELD.top + 14, min(FIELD.bottom - 14, self.y + dy * speed))

        if self.invincible > 0:
            self.invincible -= 1
        self.shoot(game)

    def shoot(self, game):
        if self.shoot_timer > 0:
            self.shoot_timer -= 1
        if self.option_timer > 0:
            self.option_timer -= 1
        if not game.held(pygame.K_z):
            return
        # 主机枪：每 4 帧两发直线弹
        if self.shoot_timer == 0:
            self.shoot_timer = 4
            game.pshots.append(PShot(self.x - 10, self.y - 12, -math.pi / 2, 15, 2.0, 4, "main"))
            game.pshots.append(PShot(self.x + 10, self.y - 12, -math.pi / 2, 15, 2.0, 4, "main"))
            if (game.frame // 4) % 2 == 0:
                game.sfx.play("shoot")
        # 子机：火力几点就几台，每 6 帧发一轮追踪弹
        if self.option_timer == 0 and self.power > 0:
            self.option_timer = 6
            for ox, oy in OPTION_POS[min(self.power, 4)]:
                game.pshots.append(
                    PShot(self.x + ox, self.y + oy - 8, -math.pi / 2, 11, 1.5, 4, "option")
                )
            game.sfx.play("option")


# ================================================================
# 第 4 步：弹幕发射函数 & 第 5 步：敌机 / Boss 的行为脚本
# ================================================================
def aim_at(x1, y1, x2, y2):
    """从 (x1, y1) 指向 (x2, y2) 的角度（弧度）"""
    return math.atan2(y2 - y1, x2 - x1)


def shoot_bullet(game, x, y, angle, speed, color="red", shape="orb", radius=4):
    """发射一颗敌弹"""
    game.ebullets.append(EBullet(x, y, angle, speed, color, shape, radius))


def fire_fan(game, x, y, aim, count, spread, speed, color, shape="orb", radius=4):
    """扇形弹：以 aim 方向为中心，均匀散开 count 颗（count=1 就是自机狙）"""
    if count <= 1:
        shoot_bullet(game, x, y, aim, speed, color, shape, radius)
        return
    start = aim - spread / 2
    step = spread / (count - 1)
    for i in range(count):
        shoot_bullet(game, x, y, start + step * i, speed, color, shape, radius)


def fire_ring(game, x, y, count, speed, offset, color, shape="orb", radius=4):
    """环形弹：360 度均匀铺开 count 颗"""
    for i in range(count):
        shoot_bullet(game, x, y, offset + i * math.tau / count, speed, color, shape, radius)


def wait(frames):
    """在关卡脚本里等待若干帧"""
    for _ in range(frames):
        yield


def spawn_enemy(game, script_func, x, y, hp, radius, color, drops=None):
    """创建一个敌机并挂上它的行为脚本（生成器）"""
    score_value = 300 if hp <= 20 else 1500
    e = Enemy(game, x, y, hp, radius, color, None, drops, score_value=score_value)
    e.gen = script_func(e, game)
    game.enemies.append(e)
    return e


def fairy_script(color, fire_kind="aimed", shots=2, interval=40, stop_y=150):
    """小妖精：飞入 -> 停留射击 shots 次 -> 飞走"""
    def script(e, game):
        while e.y < stop_y:                      # 1. 入场
            e.y += 2.4
            yield
        for _ in range(shots):                   # 2. 射击
            if fire_kind == "aimed":             # 自机狙：朝玩家方向的三向扇形
                aim = aim_at(e.x, e.y, game.player.x, game.player.y)
                fire_fan(game, e.x, e.y, aim, 3, 0.5, 2.6, color, "rice", 5)
            else:                                # 环形弹
                fire_ring(game, e.x, e.y, 10, 2.2, random.random() * math.tau, color, "orb", 4)
            for _ in range(interval):
                e.y += 0.22
                yield
        while e.y < HEIGHT + 40:                 # 3. 离场
            e.y += 2.8
            yield
    return script


def big_fairy_script(color, pattern="fan", shots=3, interval=55, stop_y=110, drift=0.8):
    """大妖精：扇形弹（fan）或 环形 + 自机狙 混合（cross）"""
    def script(e, game):
        while e.y < stop_y:
            e.y += 2.0
            yield
        for i in range(shots):
            aim = aim_at(e.x, e.y, game.player.x, game.player.y)
            if pattern == "fan":
                fire_fan(game, e.x, e.y, aim, 5, 0.9, 2.4, color, "orb", 4)
            else:
                fire_ring(game, e.x, e.y, 12, 2.0, i * 0.13, color, "orb", 4)
                fire_fan(game, e.x, e.y, aim, 1, 0, 3.0, "red", "rice", 5)
            for _ in range(interval):
                e.x = max(40, min(WIDTH - 40, e.x + drift * (1 if i % 2 == 0 else -1)))
                e.y += 0.2
                yield
        while e.y < HEIGHT + 40:
            e.y += 2.4
            yield
    return script


# ---------- Boss 的四个阶段脚本（每个都是一个无限循环的生成器） ----------
def boss_phase_1(e, game):
    """通常攻击：左右摆动 + 自机狙扇形 + 周期环形弹"""
    t = 0
    while True:
        t += 1
        e.x = WIDTH / 2 + math.sin(t / 65) * 110
        e.y = 125 + math.sin(t / 30) * 15
        if t % 60 == 0:
            aim = aim_at(e.x, e.y, game.player.x, game.player.y)
            fire_fan(game, e.x, e.y, aim, 5, 0.55, 2.7, "blue", "rice", 5)
        if t % 90 == 45:
            fire_ring(game, e.x, e.y, 14, 2.1, t * 0.04, "cyan", "orb", 4)
        yield


def boss_phase_2(e, game):
    """星符「星屑雨」：从屏幕顶端落下米弹雨 + 自机狙 + 大环形弹"""
    t = 0
    while True:
        t += 1
        e.x = WIDTH / 2 + math.sin(t / 90) * 130
        e.y = 120
        if t % 6 == 0:
            x = random.uniform(FIELD.left + 10, FIELD.right - 10)
            shoot_bullet(game, x, FIELD.top - 10, math.pi / 2 + random.uniform(-0.25, 0.25),
                         random.uniform(1.8, 2.6), "yellow", "rice", 4)
        if t % 75 == 0:
            aim = aim_at(e.x, e.y, game.player.x, game.player.y)
            fire_fan(game, e.x, e.y, aim, 3, 0.35, 3.2, "pink", "orb", 5)
        if t % 150 == 0:
            fire_ring(game, e.x, e.y, 20, 1.9, random.random() * math.tau, "purple", "orb", 4)
        yield


def boss_phase_3(e, game):
    """幻符「螺旋回廊」：四条旋臂的螺旋弹 + 定期札弹扇形"""
    t = 0
    arm = 0.0
    while True:
        t += 1
        e.x = WIDTH / 2 + math.cos(t / 80) * 60
        e.y = 125 + math.sin(t / 50) * 10
        if t % 5 == 0:
            arms = 4
            for k in range(arms):
                a = arm + k * math.tau / arms
                col = "cyan" if k % 2 == 0 else "purple"
                shoot_bullet(game, e.x, e.y, a, 2.2, col, "orb", 4)
            arm += 0.16
        if t % 240 == 120:
            aim = aim_at(e.x, e.y, game.player.x, game.player.y)
            fire_fan(game, e.x, e.y, aim, 7, 0.9, 2.9, "red", "arrow", 5)
        yield


def boss_phase_4(e, game):
    """终符「流星群」：大玉环形 + 密集自机狙 + 随机星弹"""
    t = 0
    while True:
        t += 1
        e.x = WIDTH / 2 + math.sin(t / 50) * 140
        e.y = 120 + math.sin(t / 33) * 12
        if t % 100 == 0:
            fire_ring(game, e.x, e.y, 12, 1.6, random.random() * math.tau, "orange", "big", 9)
        if t % 50 == 25:
            aim = aim_at(e.x, e.y, game.player.x, game.player.y)
            fire_fan(game, e.x, e.y, aim, 5, 0.6, 2.9, "red", "rice", 5)
        if t % 30 == 0:
            a = random.uniform(0.35, math.pi - 0.35)   # 只朝下半圆随机发射
            shoot_bullet(game, e.x, e.y, a, random.uniform(1.8, 2.8), "yellow", "star", 5)
        yield


# (阶段名, 血量, 时限秒, 脚本, 颜色)
BOSS_PHASES = [
    ("通常攻击「星屑射击」", 650, 25, boss_phase_1, "blue"),
    ("星符「星屑雨」", 720, 28, boss_phase_2, "yellow"),
    ("幻符「螺旋回廊」", 780, 30, boss_phase_3, "cyan"),
    ("终符「流星群」", 850, 35, boss_phase_4, "red"),
]


# ================================================================
# 第 1 步：游戏主类 —— 事件、更新、绘制
# ================================================================
class Game:
    def __init__(self):
        # 先设置混音器参数（单声道 16 位，方便用 array 直接合成音效），再初始化 pygame
        pygame.mixer.pre_init(22050, -16, 1, 512)
        pygame.init()
        pygame.display.set_caption(TITLE)
        self.screen = pygame.display.set_mode((WIDTH, HEIGHT))
        self.clock = pygame.time.Clock()
        self.sfx = Sfx()
        self.keys = {}                # 自己记录按键按下状态，方便「按住」判断和自动化测试
        self.bg = make_background()
        self.stars = make_stars()
        self.hiscore = 0
        self.running = True
        self.reset()
        self.state = STATE_TITLE

    # ---------------- 重置 / 初始化一局游戏 ----------------
    def reset(self):
        self.player = Player()
        self.ebullets = []            # 敌弹
        self.pshots = []              # 自机子弹
        self.enemies = []             # 敌机（含 Boss）
        self.items = []               # 道具
        self.particles = []           # 粒子
        self.score = 0
        self.graze = 0
        self.frame = 0
        self.boss = None
        self.level_gen = self.level_script()
        self.shake = 0.0              # 震屏强度
        self.flash = 0.0              # 闪白强度
        self.clear_timer = -1         # 通关倒计时（-1 表示未触发）
        self.banner_text = ""
        self.banner_timer = 0

    def held(self, key):
        return self.keys.get(key, False)

    # ---------------- 输入处理 ----------------
    def handle_events(self):
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.running = False
            elif event.type == pygame.KEYDOWN:
                self.keys[event.key] = True
                self.on_keydown(event.key)
            elif event.type == pygame.KEYUP:
                self.keys[event.key] = False

    def on_keydown(self, key):
        if key == pygame.K_ESCAPE:
            self.running = False
            return
        if self.state == STATE_TITLE:
            if key in (pygame.K_z, pygame.K_RETURN):
                self.reset()
                self.state = STATE_PLAY
                self.sfx.play("phase")
        elif self.state == STATE_PLAY:
            if key == pygame.K_p:
                self.state = STATE_PAUSE
            elif key == pygame.K_x:
                self.use_bomb()
        elif self.state == STATE_PAUSE:
            if key in (pygame.K_p, pygame.K_z, pygame.K_RETURN):
                self.state = STATE_PLAY
            elif key == pygame.K_r:
                self.reset()
                self.state = STATE_PLAY
        elif self.state in (STATE_GAMEOVER, STATE_CLEAR):
            if key == pygame.K_r:
                self.reset()
                self.state = STATE_PLAY
            elif key == pygame.K_z:
                self.reset()
                self.state = STATE_TITLE

    # ---------------- 逻辑更新（每帧一次） ----------------
    def update(self):
        if self.state == STATE_TITLE:
            self.frame += 1
            self.update_background()
            return
        if self.state == STATE_PAUSE:
            return
        if self.state in (STATE_GAMEOVER, STATE_CLEAR):
            self.frame += 1
            self.update_background()
            self.update_particles()
            return

        # ================= 以下只在 STATE_PLAY 执行 =================
        self.frame += 1
        self.update_background()
        self.player.update(self)
        self.step_level()
        self.update_enemies()
        self.update_pshots()
        self.update_ebullets()
        self.update_items()
        self.update_particles()
        self.check_clear()

        if self.banner_timer > 0:
            self.banner_timer -= 1
        if self.shake > 0:
            self.shake = max(0.0, self.shake - 0.8)
        if self.flash > 0:
            self.flash = max(0.0, self.flash - 0.05)

    def update_background(self):
        for s in self.stars:
            s["y"] += s["speed"]
            if s["y"] > HEIGHT:
                s["y"] = -4
                s["x"] = random.uniform(0, WIDTH)

    # ---------------- 关卡脚本：每一帧推进一步 ----------------
    def step_level(self):
        try:
            next(self.level_gen)
        except StopIteration:
            pass

    def level_script(self):
        """整关的剧本：生成器每 yield 一次 = 过一帧"""
        # 第 1 波：左右各一只小妖精，各打两发自机狙
        spawn_enemy(self, fairy_script("blue", "aimed", 2, 42, 140), 120, -20, 14, 12, "blue", {"point": 1})
        spawn_enemy(self, fairy_script("blue", "aimed", 2, 42, 140), WIDTH - 120, -20, 14, 12, "blue", {"point": 1})
        yield from wait(80)

        # 第 2 波：三只环形弹妖精
        for i, x in enumerate((90, WIDTH // 2, WIDTH - 90)):
            spawn_enemy(self, fairy_script("green", "ring", 3, 45, 130 + i * 15),
                        x, -20 - i * 25, 16, 12, "green", {"point": 1})
        yield from wait(120)

        # 第 3 波：两只大妖精（扇形 / 交叉），掉落火力
        spawn_enemy(self, big_fairy_script("orange", "fan", 3, 55, 110, 0.8),
                    120, -30, 48, 17, "orange", {"power": 1, "point": 2})
        spawn_enemy(self, big_fairy_script("purple", "cross", 3, 55, 110, 0.8),
                    WIDTH - 120, -30, 48, 17, "purple", {"power": 1, "point": 2})
        yield from wait(170)

        # 第 4 波：四只蓝色小妖精依次入场
        for x in (100, 170, WIDTH - 170, WIDTH - 100):
            spawn_enemy(self, fairy_script("blue", "aimed", 2, 36, 150), x, -20, 14, 12, "blue", {"point": 1})
            yield from wait(22)
        yield from wait(110)

        # 第 5 波：环形 + 自机狙混编
        spawn_enemy(self, fairy_script("green", "ring", 2, 50, 120),
                    WIDTH // 2, -20, 18, 13, "green", {"power": 1, "point": 1})
        spawn_enemy(self, fairy_script("pink", "aimed", 2, 40, 160), 100, -20, 14, 12, "pink", {"point": 1})
        spawn_enemy(self, fairy_script("pink", "aimed", 2, 40, 160), WIDTH - 100, -20, 14, 12, "pink", {"point": 1})
        yield from wait(150)

        # 第 6 波：两只大妖精
        spawn_enemy(self, big_fairy_script("red", "cross", 3, 50, 100, 1.0),
                    140, -30, 52, 17, "red", {"power": 1, "point": 2})
        spawn_enemy(self, big_fairy_script("cyan", "fan", 3, 50, 100, 1.0),
                    WIDTH - 140, -30, 52, 17, "cyan", {"power": 1, "point": 2})
        yield from wait(180)

        # 第 7 波：六只小妖精分两列依次入场
        for i in range(6):
            x = 110 + (i % 2) * (WIDTH - 220)
            color = "yellow" if i % 2 else "pink"
            spawn_enemy(self, fairy_script(color, "aimed", 2, 32, 110 + (i // 2) * 20),
                        x, -20, 14, 12, color, {"point": 1})
            yield from wait(18)
        yield from wait(140)

        # Boss 登场：先闪 WARNING 横幅，再放 Boss
        self.banner_text = "WARNING !!  强敌接近"
        self.banner_timer = 120
        self.sfx.play("phase")
        yield from wait(120)
        self.boss = Boss(self, BOSS_PHASES)
        self.enemies.append(self.boss)
        while self.boss.alive:            # 等 Boss 被击败（脚本结束）
            yield

    # ---------------- 敌机 ----------------
    def update_enemies(self):
        for e in self.enemies:
            if e.alive:
                e.update()
        self.enemies = [e for e in self.enemies if e.alive]

    def kill_enemy(self, e):
        e.alive = False
        self.sfx.play("enemy_down")
        self.score += e.score_value
        self.spawn_explosion(e.x, e.y, e.color, 12)
        for kind, n in e.drops.items():
            for _ in range(n):
                self.items.append(Item(e.x, e.y, kind))

    def nearest_enemy(self, x, y):
        best, best_d = None, 1e18
        for e in self.enemies:
            if not e.alive:
                continue
            if e.is_boss and e.invuln > 0:
                continue
            d = (e.x - x) ** 2 + (e.y - y) ** 2
            if d < best_d:
                best, best_d = e, d
        return best

    def on_boss_defeated(self):
        self.clear_bullets(give_score=True)
        self.score += 30000 + self.player.lives * 5000 + self.player.bombs * 3000
        self.flash = 1.0
        self.shake = 26
        self.clear_timer = 150            # 1.5 秒后进入通关结算
        self.banner_text = "Boss 击破！"
        self.banner_timer = 150

    # ---------------- 自机子弹 ----------------
    def update_pshots(self):
        for s in self.pshots:
            s.update(self)
        for s in self.pshots:
            if not s.alive:
                continue
            for e in self.enemies:
                if not e.alive:
                    continue
                if e.is_boss and e.invuln > 0:
                    continue
                dx = s.x - e.x
                dy = s.y - e.y
                rr = s.radius + e.radius
                if dx * dx + dy * dy <= rr * rr:
                    s.alive = False
                    e.hp -= s.damage
                    e.hit_flash = 3
                    self.spawn_particles(s.x, s.y, "cyan", 1)
                    if e.hp <= 0 and not e.is_boss:
                        self.kill_enemy(e)
                    break
        self.pshots = [s for s in self.pshots if s.alive]

    # ---------------- 敌弹：移动 + 擦弹 + 命中判定 ----------------
    def update_ebullets(self):
        p = self.player
        px, py = p.x, p.y
        graze_r = p.graze_radius
        hit_r = p.hitbox
        hit = False
        for b in self.ebullets:
            b.update()
            if not b.alive:
                continue
            dx = b.x - px
            dy = b.y - py
            d2 = dx * dx + dy * dy
            if d2 <= (graze_r + b.radius) ** 2:
                if not b.grazed:
                    b.grazed = True
                    self.graze += 1
                    self.score += 200
                    if self.graze % 3 == 0:
                        self.sfx.play("graze")
                    self.spawn_particles(b.x, b.y, "white", 1)
                # 真正的被弹判定：只比判定点(3.5)略大一点
                if p.invincible <= 0 and d2 <= (hit_r + b.radius * 0.85) ** 2:
                    hit = True
                    b.alive = False
                    self.spawn_particles(b.x, b.y, b.color, 5)
        self.ebullets = [b for b in self.ebullets if b.alive]
        if hit and p.invincible <= 0:
            self.player_hit()

    def player_hit(self):
        p = self.player
        p.lives -= 1
        self.sfx.play("death")
        self.shake = 20
        self.flash = 0.35
        self.spawn_explosion(p.x, p.y, "red", 24)
        # 清除身边 140 像素内的子弹，避免连环撞
        kept = []
        for b in self.ebullets:
            if (b.x - p.x) ** 2 + (b.y - p.y) ** 2 < 140 ** 2:
                self.spawn_particles(b.x, b.y, b.color, 2)
                self.score += 50
            else:
                kept.append(b)
        self.ebullets = kept
        p.invincible = 200
        p.power = max(0, p.power - 1)     # 中弹掉一级火力
        if p.lives <= 0:
            self.state = STATE_GAMEOVER
            self.hiscore = max(self.hiscore, self.score)

    def clear_bullets(self, give_score=False):
        if give_score:
            self.score += 50 * len(self.ebullets)
        for b in self.ebullets:
            self.spawn_particles(b.x, b.y, b.color, 1)
        self.ebullets.clear()

    def use_bomb(self):
        """灵击：清空全屏敌弹 + 对全场敌人造成伤害 + 长时间无敌"""
        p = self.player
        if p.bombs <= 0 or p.invincible > 90:
            return
        p.bombs -= 1
        p.invincible = max(p.invincible, 150)
        self.sfx.play("bomb")
        self.shake = 22
        self.flash = 0.55
        self.clear_bullets(give_score=True)
        for e in self.enemies:
            if not e.alive or (e.is_boss and e.invuln > 0):
                continue
            e.hp -= 90
            e.hit_flash = 3
            if e.hp <= 0 and not e.is_boss:
                self.kill_enemy(e)
        # 环形爆发特效
        for i in range(28):
            a = i / 28 * math.tau
            self.particles.append(Particle(
                p.x, p.y, math.cos(a) * 9, math.sin(a) * 9,
                random.uniform(28, 46), 3.5, (255, 230, 140)))

    # ---------------- 道具 ----------------
    def update_items(self):
        p = self.player
        magnet_all = p.y < 140            # 经典「上避」：飞到屏幕上方自动吸收全部道具
        for it in self.items:
            it.age += 1
            dx = p.x - it.x
            dy = p.y - it.y
            d = math.hypot(dx, dy)
            if magnet_all or d < 75:
                if d > 1:
                    sp = min(12.0, 6.0 + it.age * 0.1)
                    it.x += dx / d * sp
                    it.y += dy / d * sp
                it.vy = 0
            else:
                it.vy = min(1.8, it.vy + 0.05)
                it.x += it.vx
                it.y += it.vy
                it.vx *= 0.98
            if d < 18:
                it.alive = False
                self.collect_item(it)
        self.items = [it for it in self.items if it.alive]

    def collect_item(self, it):
        p = self.player
        if it.kind == "power":
            if p.power < p.max_power:
                p.power += 1
                self.sfx.play("power")
            else:
                self.score += 2000
                self.sfx.play("item")
            self.spawn_particles(p.x, p.y - 10, "red", 4)
        else:
            self.score += 1000
            self.sfx.play("item")
            self.spawn_particles(p.x, p.y - 10, "blue", 4)

    # ---------------- 粒子 & 通关 ----------------
    def spawn_particles(self, x, y, color_name, n):
        if len(self.particles) > 600:
            return
        color = COLORS[color_name]
        for _ in range(n):
            a = random.uniform(0, math.tau)
            sp = random.uniform(0.5, 3.5)
            self.particles.append(Particle(
                x, y, math.cos(a) * sp, math.sin(a) * sp,
                random.randint(12, 28), random.uniform(2, 4), color))

    def spawn_explosion(self, x, y, color_name, n):
        if len(self.particles) > 700:
            return
        color = COLORS[color_name]
        for _ in range(n):
            a = random.uniform(0, math.tau)
            sp = random.uniform(1.0, 6.5)
            self.particles.append(Particle(
                x, y, math.cos(a) * sp, math.sin(a) * sp,
                random.randint(16, 34), random.uniform(2.5, 5), color))

    def update_particles(self):
        for p in self.particles:
            p.update()
        self.particles = [p for p in self.particles if p.life > 0]

    def check_clear(self):
        if self.clear_timer > 0:
            self.clear_timer -= 1
            if self.clear_timer == 0:
                self.state = STATE_CLEAR
                self.hiscore = max(self.hiscore, self.score)
                self.sfx.play("phase")

    # ---------------- 绘制 ----------------
    def draw(self):
        screen = self.screen
        screen.blit(self.bg, (0, 0))
        self.draw_stars(screen)

        if self.state == STATE_TITLE:
            self.draw_title(screen)
        else:
            # 震屏：世界里的东西整体随机偏移一点
            ox = oy = 0.0
            if self.shake > 0:
                ox = random.uniform(-self.shake, self.shake)
                oy = random.uniform(-self.shake, self.shake)
            self.draw_world(screen, ox, oy)
            self.draw_hud(screen)
            if self.state == STATE_PAUSE:
                self.draw_overlay(screen, "暂停中", "按 P 继续   /   按 R 重新开始", (140, 210, 255))
            elif self.state == STATE_GAMEOVER:
                self.draw_overlay(screen, "游戏结束", f"得分 {self.score:09,d}      按 R 再来一局", (255, 110, 130))
            elif self.state == STATE_CLEAR:
                self.draw_overlay(screen, "通关！", f"得分 {self.score:09,d}      按 R 再来一局", (255, 224, 120))

        # 闪白（灵击、阶段切换、Boss 击破时）
        if self.flash > 0:
            f = pygame.Surface((WIDTH, HEIGHT))
            f.fill((255, 255, 255))
            f.set_alpha(int(160 * min(1.0, self.flash)))
            screen.blit(f, (0, 0))

        pygame.display.flip()

    def draw_stars(self, screen):
        for s in self.stars:
            b = max(0, min(255, s["bright"]))
            col = (b, b, min(255, b + 30))
            if s["size"] == 1:
                screen.set_at((int(s["x"]), int(s["y"])), col)
            else:
                screen.fill(col, (int(s["x"]), int(s["y"]), 2, 2))

    def draw_world(self, screen, ox, oy):
        pygame.draw.rect(screen, (74, 86, 160), FIELD, 1)

        # 道具
        for it in self.items:
            spr = item_sprite(it.kind)
            screen.blit(spr, (it.x - spr.get_width() / 2 + ox, it.y - spr.get_height() / 2 + oy))

        # 敌机
        for e in self.enemies:
            self.draw_enemy(screen, e, ox, oy)

        # 自机
        if self.state != STATE_GAMEOVER:
            self.draw_player(screen, ox, oy)

        # 自机子弹
        for s in self.pshots:
            color = "cyan" if s.kind == "main" else "pink"
            spr = rotated_sprite(color, "rice", 4, math.atan2(s.vy, s.vx))
            screen.blit(spr, (s.x - spr.get_width() / 2 + ox, s.y - spr.get_height() / 2 + oy))

        # 敌弹：裁剪在游戏区域内绘制（这样子弹飞出边框会被切掉）
        screen.set_clip(FIELD)
        for b in self.ebullets:
            if b.shape in ("orb", "big", "star"):
                spr = bullet_sprite(b.color, b.shape, b.radius)
            else:
                spr = rotated_sprite(b.color, b.shape, b.radius, b.angle)
            screen.blit(spr, (b.x - spr.get_width() / 2 + ox, b.y - spr.get_height() / 2 + oy))
        screen.set_clip(None)

        # 粒子
        for p in self.particles:
            t = p.life / p.max_life
            c = p.color
            col = (int(c[0] * t), int(c[1] * t), int(c[2] * t))
            pygame.draw.circle(screen, col, (int(p.x + ox), int(p.y + oy)), max(1, int(p.radius * t)))

        # Boss 血条
        if self.boss is not None and self.boss.alive:
            self.draw_boss_bar(screen, self.boss)

        # 横幅提示（WARNING / Boss 击破）
        if self.banner_timer > 0:
            alpha = min(1.0, self.banner_timer / 30)
            bar = pygame.Surface((WIDTH, 54), pygame.SRCALPHA)
            bar.fill((20, 10, 40, int(175 * alpha)))
            y = 292
            screen.blit(bar, (0, y - 12))
            txt = get_font(28, True).render(self.banner_text, True, (255, 220, 230))
            txt.set_alpha(int(255 * alpha))
            screen.blit(txt, (WIDTH // 2 - txt.get_width() // 2, y))

    def draw_enemy(self, screen, e, ox, oy):
        x = e.x + ox
        y = e.y + oy
        if e.is_boss:
            glow = glow_sprite(e.color, 92)
            screen.blit(glow, (x - 92, y - 92))
            # 围绕 Boss 旋转的彩色光点
            for i in range(10):
                a = e.t * 0.03 + i * math.tau / 10
                spr = bullet_sprite(e.color, "orb", 4)
                screen.blit(spr, (x + math.cos(a) * 46 - spr.get_width() / 2,
                                  y + math.sin(a) * 46 - spr.get_height() / 2))
            spr = fairy_sprite(e.color, e.radius)
            screen.blit(spr, (x - spr.get_width() / 2, y - spr.get_height() / 2))
            if e.invuln > 0:
                pygame.draw.circle(screen, (255, 255, 255), (int(x), int(y)), e.radius + 6, 2)
        else:
            spr = fairy_sprite(e.color, e.radius)
            screen.blit(spr, (x - spr.get_width() / 2, y - spr.get_height() / 2))
            if e.hit_flash > 0:
                pygame.draw.circle(screen, (255, 255, 255), (int(x), int(y)), e.radius + 2, 2)

    def draw_player(self, screen, ox, oy):
        p = self.player
        # 受击后的无敌时间：闪烁（每 4 帧隐一次）
        if p.invincible > 0 and (self.frame // 4) % 2 == 0:
            return
        px = p.x + ox
        py = p.y + oy
        # 子机
        opt_spr = bullet_sprite("red", "orb", 6)
        for dx, dy in OPTION_POS[min(p.power, 4)]:
            screen.blit(opt_spr, (px + dx - opt_spr.get_width() / 2,
                                  py + dy - opt_spr.get_height() / 2))
        # 自机本体（红白巫女风小球）
        pygame.draw.circle(screen, (70, 30, 90), (int(px), int(py)), 12)
        pygame.draw.circle(screen, (250, 245, 255), (int(px), int(py)), 10)
        pygame.draw.circle(screen, (230, 60, 90), (int(px), int(py)), 10, 2)
        # 头顶蝴蝶结
        pygame.draw.polygon(screen, (230, 60, 90),
                            [(px - 11, py - 12), (px - 2, py - 8), (px - 11, py - 4)])
        pygame.draw.polygon(screen, (230, 60, 90),
                            [(px + 11, py - 12), (px + 2, py - 8), (px + 11, py - 4)])
        # 判定点
        pygame.draw.circle(screen, (255, 80, 120), (int(px), int(py)), 3)
        if p.focus:
            pygame.draw.circle(screen, (255, 255, 255), (int(px), int(py)), 2)
            ring = graze_ring_sprite(p.graze_radius)
            screen.blit(ring, (px - ring.get_width() / 2, py - ring.get_height() / 2))

    def draw_boss_bar(self, screen, boss):
        x0, y0, w, h = 70, 84, WIDTH - 140, 8
        # 阶段星标：已打完的 = 金色，当前 = 粉色，未打 = 暗色
        n = len(boss.phases)
        for i in range(n):
            cx = x0 + (i + 0.5) * w / n
            if i < boss.phase_index:
                col = (255, 210, 90)
            elif i == boss.phase_index:
                col = (255, 120, 150)
            else:
                col = (80, 90, 130)
            pygame.draw.circle(screen, col, (int(cx), y0 - 10), 4)
        # 血条
        pygame.draw.rect(screen, (40, 44, 80), (x0, y0, w, h), border_radius=4)
        ratio = max(0.0, boss.hp / boss.max_hp)
        pygame.draw.rect(screen, COLORS[boss.color], (x0, y0, int(w * ratio), h), border_radius=4)
        # 阶段名与倒计时
        screen.blit(get_font(15).render(boss.phase_name, True, (255, 240, 220)), (x0, y0 + 12))
        timer = max(0, boss.time_left // FPS)
        t_surf = get_font(24, True).render(f"{timer:02d}", True, (255, 255, 255))
        screen.blit(t_surf, (x0 + w - t_surf.get_width(), y0 + 8))

    def draw_hud(self, screen):
        p = self.player
        # 左上：得分 / 最高分
        screen.blit(get_font(16).render(f"得分 {self.score:09,d}", True, (235, 240, 255)), (18, 14))
        screen.blit(get_font(13).render(f"最高 {max(self.hiscore, self.score):09,d}", True, (160, 175, 220)), (18, 36))

        # 右上：残机 / 灵击（★ 的数量，最多显示 3 颗）
        f = get_font(15)
        n_lives = max(0, min(3, p.lives))
        n_bombs = max(0, min(3, p.bombs))
        lives = f.render("残机 " + "★" * n_lives + "☆" * (3 - n_lives), True, (255, 150, 170))
        screen.blit(lives, (WIDTH - 18 - lives.get_width(), 14))
        bombs = f.render("灵击 " + "★" * n_bombs + "☆" * (3 - n_bombs), True, (150, 220, 255))
        screen.blit(bombs, (WIDTH - 18 - bombs.get_width(), 36))

        # 左下：火力条
        screen.blit(f.render("火力", True, (255, 210, 160)), (18, HEIGHT - 32))
        for i in range(p.max_power):
            x = 62 + i * 26
            y = HEIGHT - 28
            pygame.draw.rect(screen, (60, 64, 100), (x, y, 20, 10), border_radius=3)
            if i < p.power:
                pygame.draw.rect(screen, (255, 90, 120), (x, y, 20, 10), border_radius=3)

        # 右下：擦弹数
        g_txt = f.render(f"擦弹 {self.graze}", True, (200, 220, 255))
        screen.blit(g_txt, (WIDTH - 18 - g_txt.get_width(), HEIGHT - 32))

    def draw_title(self, screen):
        t = self.frame
        # 装饰：围绕标题旋转的彩色弹幕环
        cx, cy = WIDTH // 2, 250
        names = ["red", "pink", "blue", "cyan", "yellow", "green", "purple", "orange"]
        for i in range(36):
            a = i / 36 * math.tau + t * 0.01
            r = 150 + math.sin(t * 0.02 + i) * 10
            spr = bullet_sprite(names[i % 8], "orb", 4)
            x = cx + math.cos(a) * r
            y = cy + math.sin(a) * r * 0.55
            screen.blit(spr, (x - spr.get_width() / 2, y - spr.get_height() / 2))

        # 标题（带一层阴影）
        title_font = get_font(52, True)
        title = title_font.render("东方星屑祭", True, (255, 235, 245))
        shadow = title_font.render("东方星屑祭", True, (130, 40, 100))
        tx = WIDTH // 2 - title.get_width() // 2
        screen.blit(shadow, (tx + 3, 113))
        screen.blit(title, (tx, 110))

        sub = get_font(17).render("～ Starfall Danmaku ～", True, (190, 200, 255))
        screen.blit(sub, (WIDTH // 2 - sub.get_width() // 2, 184))

        # 闪烁的开始提示
        if (t // 30) % 2 == 0:
            prompt = get_font(24, True).render("按 Z 开始游戏", True, (255, 224, 120))
            screen.blit(prompt, (WIDTH // 2 - prompt.get_width() // 2, 370))

        # 操作说明
        lines = [
            "方向键 / WASD   移动",
            "Z   射击（按住连发）",
            "X   灵击（清屏炸弹）",
            "Shift   低速移动（显示判定点）",
            "P 暂停    R 重新开始    Esc 退出",
        ]
        f = get_font(15)
        for i, line in enumerate(lines):
            txt = f.render(line, True, (200, 210, 240))
            screen.blit(txt, (WIDTH // 2 - txt.get_width() // 2, 438 + i * 26))

        hi = get_font(14).render(f"最高得分 {self.hiscore:09,d}", True, (150, 165, 210))
        screen.blit(hi, (WIDTH // 2 - hi.get_width() // 2, HEIGHT - 36))

    def draw_overlay(self, screen, title, sub, color):
        ov = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        ov.fill((6, 8, 24, 175))
        screen.blit(ov, (0, 0))
        t1 = get_font(44, True).render(title, True, color)
        screen.blit(t1, (WIDTH // 2 - t1.get_width() // 2, HEIGHT // 2 - 72))
        t2 = get_font(18).render(sub, True, (232, 236, 255))
        screen.blit(t2, (WIDTH // 2 - t2.get_width() // 2, HEIGHT // 2 + 8))

    # ---------------- 主循环 ----------------
    def run(self):
        while self.running:
            self.clock.tick(FPS)      # 把帧率锁在 60
            self.handle_events()
            self.update()
            self.draw()
        pygame.quit()


def main():
    Game().run()


if __name__ == "__main__":
    main()
