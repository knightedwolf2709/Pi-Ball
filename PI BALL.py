import pygame
import sys
import math
import random

# Initialize pygame
pygame.init()

# Screen dimensions
WIDTH, HEIGHT = 1366, 768
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("PI BALL")

font = pygame.font.Font(None, 50)
font_xl = pygame.font.Font(None, 92)
font_lg = pygame.font.Font(None, 64)
font_md = pygame.font.Font(None, 46)
font_sm = pygame.font.Font(None, 26)
font_xs = pygame.font.Font(None, 22)

# Colors
WHITE = (255, 255, 255)
BLACK = (0, 0, 0)
RED = (255, 100, 0)
BLUE = (51, 156, 255)
YELLOW = (255, 215, 0)
GREEN = (34, 139, 34)
DARK_GREEN = (22, 98, 28)
CYAN = (80, 216, 230)
GRAY = (180, 180, 180)
ORANGE = (255, 165, 0)

# Safe image loader (handles missing files cleanly)
def load_bg(filename):
    try:
        img = pygame.image.load(filename)
        return pygame.transform.scale(img, (WIDTH, HEIGHT))
    except (pygame.error, FileNotFoundError) as e:
        print(f"Unable to load {filename}: {e}")
        return None

background_start = load_bg("intro.png")
background_game = load_bg("bG2.png")

clock = pygame.time.Clock()

# Arena & Match Settings (aligned to bG2.png field lines)
ARENA_LEFT = 22
ARENA_RIGHT = WIDTH - 22
ARENA_TOP = 78
ARENA_BOTTOM = 690
ARENA_MARGIN = 40  # kept for fallback field

PLAYER_RADIUS = 20
PLAYER_SPEED = 6.5
DASH_SPEED = 18.5
DASH_DURATION = 10      # frames
DASH_COOLDOWN = 75      # frames (~1.25s)
STUN_DURATION = 22      # frames when dash-tackled

BALL_RADIUS = 11
BALL_FRICTION = 0.985
MIN_KICK_SPEED = 12
MAX_KICK_SPEED = 24
MAX_CHARGE_FRAMES = 40  # ~0.67s for full power shot
PICKUP_COOLDOWN = 14

GOAL_WIDTH = 30
GOAL_HEIGHT = 190
GOAL_TOP = (ARENA_TOP + ARENA_BOTTOM) // 2 - GOAL_HEIGHT // 2
GOAL_BOTTOM = (ARENA_TOP + ARENA_BOTTOM) // 2 + GOAL_HEIGHT // 2

TIME_LIMIT = 90         # seconds
WIN_SCORE = 5

# ---------- Helper Factories ----------
def make_player(x, y, color, facing_x):
    return {
        "pos": [float(x), float(y)],
        "vel": [0.0, 0.0],
        "dir": [facing_x, 0.0],
        "color": color,
        "dash_timer": 0,
        "dash_cd": 0,
        "stun_timer": 0,
        "charging": False,
        "charge": 0,
    }

def make_ball():
    return {
        "pos": [float(WIDTH // 2), float((ARENA_TOP + ARENA_BOTTOM) // 2)],
        "vel": [0.0, 0.0],
        "holder": None,
        "pickup_cd": 0,
        "trail": [],
    }

def spawn_particles(particles, x, y, color, count=20, speed_range=(2, 8)):
    for _ in range(count):
        angle = random.uniform(0, math.tau)
        speed = random.uniform(*speed_range)
        particles.append({
            "pos": [float(x), float(y)],
            "vel": [math.cos(angle) * speed, math.sin(angle) * speed],
            "life": random.randint(18, 38),
            "color": color,
            "size": random.randint(3, 6),
        })

def update_and_draw_particles(particles):
    for p in particles[:]:
        p["pos"][0] += p["vel"][0]
        p["pos"][1] += p["vel"][1]
        p["vel"][0] *= 0.94
        p["vel"][1] *= 0.94
        p["life"] -= 1
        if p["life"] <= 0:
            particles.remove(p)
        else:
            pygame.draw.circle(screen, p["color"], (int(p["pos"][0]), int(p["pos"][1])), p["size"])

def reset_round(p1, p2, ball):
    center_y = float((ARENA_TOP + ARENA_BOTTOM) // 2)

    p1["pos"] = [float(WIDTH // 4), center_y]
    p1["vel"] = [0.0, 0.0]
    p1["dir"] = [1.0, 0.0]
    p1["dash_timer"] = p1["dash_cd"] = p1["stun_timer"] = p1["charge"] = 0
    p1["charging"] = False

    p2["pos"] = [float(3 * WIDTH // 4), center_y]
    p2["vel"] = [0.0, 0.0]
    p2["dir"] = [-1.0, 0.0]
    p2["dash_timer"] = p2["dash_cd"] = p2["stun_timer"] = p2["charge"] = 0
    p2["charging"] = False

    ball["pos"] = [float(WIDTH // 2), center_y]
    ball["vel"] = [0.0, 0.0]
    ball["holder"] = None
    ball["pickup_cd"] = 0
    ball["trail"].clear()

def clamp_player(pos):
    pos[0] = max(ARENA_LEFT + PLAYER_RADIUS, min(ARENA_RIGHT - PLAYER_RADIUS, pos[0]))
    pos[1] = max(ARENA_TOP + PLAYER_RADIUS, min(ARENA_BOTTOM - PLAYER_RADIUS, pos[1]))

# ---------- Aesthetic Opening Screen (Original Layout + Glass Instructions Card) ----------
def draw_chevron(surface, cx, cy, is_open, color):
    if is_open:
        pts = [(cx - 6, cy + 3), (cx + 6, cy + 3), (cx, cy - 4)]
    else:
        pts = [(cx - 6, cy - 3), (cx + 6, cy - 3), (cx, cy + 4)]
    pygame.draw.polygon(surface, color, pts)

def opening_screen():
    team1_name = ""
    team2_name = ""
    current_input = ""
    input_active = None
    show_instructions = False

    # Original input field positions
    input_rects = {
        "team1": pygame.Rect(WIDTH // 2 - 200, HEIGHT // 3 + 50, 400, 50),
        "team2": pygame.Rect(WIDTH // 2 - 200, HEIGHT // 3 + 120, 400, 50),
    }

    # Sleek dropdown toggle button aligned cleanly with the input fields
    instr_button = pygame.Rect(WIDTH // 2 - 200, HEIGHT // 3 + 186, 400, 42)

    # Compact two-column card so it stays neatly between the player graphics
    panel_w = 500
    panel_h = 205
    instr_panel = pygame.Rect(WIDTH // 2 - panel_w // 2, instr_button.bottom + 10, panel_w, panel_h)

    # Original start button (shifts down neatly when dropdown is open)
    start_button = pygame.Rect(WIDTH // 2 - 105, HEIGHT // 2 + 150, 210, 52)

    while True:
        start_button.y = instr_panel.bottom + 16 if show_instructions else HEIGHT // 2 + 150
        mouse_pos = pygame.mouse.get_pos()

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()

            elif event.type == pygame.MOUSEBUTTONDOWN:
                if instr_button.collidepoint(event.pos):
                    show_instructions = not show_instructions
                    continue

                for key, rect in input_rects.items():
                    if rect.collidepoint(event.pos):
                        input_active = key
                        current_input = team1_name if key == "team1" else team2_name
                        break
                else:
                    input_active = None

                if start_button.collidepoint(event.pos) and team1_name and team2_name:
                    return team1_name, team2_name

            elif event.type == pygame.KEYDOWN and input_active:
                if event.key == pygame.K_BACKSPACE:
                    current_input = current_input[:-1]
                elif event.key == pygame.K_RETURN:
                    if input_active == "team1":
                        team1_name = current_input.upper()
                    elif input_active == "team2":
                        team2_name = current_input.upper()
                    input_active = None
                else:
                    current_input += event.unicode

                if input_active == "team1":
                    team1_name = current_input.upper()
                elif input_active == "team2":
                    team2_name = current_input.upper()

        # Draw background
        if background_start:
            screen.blit(background_start, (0, 0))
        else:
            screen.fill(WHITE)

        # Draw original input fields
        for key, rect in input_rects.items():
            pygame.draw.rect(screen, WHITE if background_start else BLUE, rect, 2)
            text = team1_name if key == "team1" else team2_name
            input_text = font.render(text or f" {key.capitalize()} ", True, BLUE)
            screen.blit(input_text, (rect.x + 10, rect.y + 10))

        # Draw aesthetic Instructions toggle button with hover glow & crisp chevron
        btn_hover = instr_button.collidepoint(mouse_pos)
        btn_surf = pygame.Surface(instr_button.size, pygame.SRCALPHA)
        bg_alpha = 235 if (btn_hover or show_instructions) else 205
        pygame.draw.rect(btn_surf, (16, 22, 34, bg_alpha), btn_surf.get_rect(), border_radius=10)
        border_col = CYAN if (btn_hover or show_instructions) else BLUE
        pygame.draw.rect(btn_surf, (*border_col, 240), btn_surf.get_rect(), 2, border_radius=10)
        screen.blit(btn_surf, instr_button.topleft)

        instr_label = font_sm.render("HOW TO PLAY", True, WHITE)
        label_x = instr_button.centerx - instr_label.get_width() // 2 - 10
        label_y = instr_button.centery - instr_label.get_height() // 2
        screen.blit(instr_label, (label_x, label_y))
        draw_chevron(screen, label_x + instr_label.get_width() + 16, instr_button.centery, show_instructions, CYAN)

        # Draw aesthetic translucent glass Instructions card
        if show_instructions:
            # Soft drop shadow
            shadow_surf = pygame.Surface((panel_w + 10, panel_h + 10), pygame.SRCALPHA)
            pygame.draw.rect(shadow_surf, (0, 0, 0, 80), shadow_surf.get_rect(), border_radius=14)
            screen.blit(shadow_surf, (instr_panel.x - 5, instr_panel.y + 4))

            # Card body
            card_surf = pygame.Surface((panel_w, panel_h), pygame.SRCALPHA)
            pygame.draw.rect(card_surf, (14, 20, 32, 225), card_surf.get_rect(), border_radius=12)
            pygame.draw.rect(card_surf, (*CYAN, 170), card_surf.get_rect(), 2, border_radius=12)

            # Vertical divider between Player 1 and Player 2
            mid_x = panel_w // 2
            pygame.draw.line(card_surf, (255, 255, 255, 45), (mid_x, 16), (mid_x, 118), 1)
            # Horizontal divider above Rules
            pygame.draw.line(card_surf, (255, 255, 255, 45), (20, 128), (panel_w - 20, 128), 1)

            screen.blit(card_surf, instr_panel.topleft)

            # Left column: Player 1 (Blue)
            p1_hdr = font_sm.render("PLAYER 1  •  BLUE", True, BLUE)
            screen.blit(p1_hdr, (instr_panel.x + 24, instr_panel.y + 18))
            p1_lines = [
                ("Move:", "Arrow Keys"),
                ("Shoot:", "Hold & Release ENTER"),
                ("Dash:", "Tap ENTER"),
            ]
            y = instr_panel.y + 48
            for k, v in p1_lines:
                ks = font_xs.render(k, True, YELLOW)
                vs = font_xs.render(v, True, WHITE)
                screen.blit(ks, (instr_panel.x + 24, y))
                screen.blit(vs, (instr_panel.x + 80, y))
                y += 24

            # Right column: Player 2 (Red)
            p2_hdr = font_sm.render("PLAYER 2  •  RED", True, RED)
            screen.blit(p2_hdr, (instr_panel.x + mid_x + 20, instr_panel.y + 18))
            p2_lines = [
                ("Move:", "WASD Keys"),
                ("Shoot:", "Hold & Release SPACE"),
                ("Dash:", "Tap SPACE"),
            ]
            y = instr_panel.y + 48
            for k, v in p2_lines:
                ks = font_xs.render(k, True, YELLOW)
                vs = font_xs.render(v, True, WHITE)
                screen.blit(ks, (instr_panel.x + mid_x + 20, y))
                screen.blit(vs, (instr_panel.x + mid_x + 76, y))
                y += 24

            # Bottom rules row (centered neatly)
            rules = [
                ("STEAL:", "Dash into the ball holder to stun & steal"),
                ("WIN:", "First to 5 goals  •  Tied at 00:00 = Golden Goal"),
            ]
            ry = instr_panel.y + 142
            for label, desc in rules:
                ls = font_xs.render(label, True, CYAN)
                ds = font_xs.render(desc, True, (225, 232, 240))
                total_w = ls.get_width() + 8 + ds.get_width()
                rx = instr_panel.centerx - total_w // 2
                screen.blit(ls, (rx, ry))
                screen.blit(ds, (rx + ls.get_width() + 8, ry))
                ry += 25

        # Draw polished Start Game button
        start_ready = bool(team1_name and team2_name)
        btn_color = (34, 150, 54) if start_ready else (45, 115, 55)
        if start_button.collidepoint(mouse_pos) and start_ready:
            btn_color = (42, 175, 65)
        pygame.draw.rect(screen, btn_color, start_button, border_radius=10)
        pygame.draw.rect(screen, WHITE if start_ready else (200, 220, 200), start_button, 2, border_radius=10)
        start_text = font_md.render("Start Game", True, WHITE)
        screen.blit(
            start_text,
            (start_button.centerx - start_text.get_width() // 2,
             start_button.centery - start_text.get_height() // 2),
        )

        pygame.display.flip()
        clock.tick(60)

# ---------- In-Game Drawing ----------
def draw_fallback_field():
    screen.fill(DARK_GREEN)
    stripe_w = WIDTH // 10
    for i in range(0, 10, 2):
        pygame.draw.rect(screen, GREEN, (i * stripe_w, 0, stripe_w, HEIGHT))
    pygame.draw.rect(screen, WHITE, (ARENA_MARGIN, ARENA_MARGIN, WIDTH - 2 * ARENA_MARGIN, HEIGHT - 2 * ARENA_MARGIN), 4)
    pygame.draw.line(screen, WHITE, (WIDTH // 2, ARENA_MARGIN), (WIDTH // 2, HEIGHT - ARENA_MARGIN), 4)
    pygame.draw.circle(screen, WHITE, (WIDTH // 2, HEIGHT // 2), 95, 4)
    pygame.draw.circle(screen, WHITE, (WIDTH // 2, HEIGHT // 2), 8)
    pygame.draw.rect(screen, WHITE, (ARENA_MARGIN, HEIGHT // 2 - 170, 130, 340), 3)
    pygame.draw.rect(screen, WHITE, (WIDTH - ARENA_MARGIN - 130, HEIGHT // 2 - 170, 130, 340), 3)

def draw_goals():
    # Left goal (P1 defends, P2 scores here)
    pygame.draw.rect(screen, (20, 60, 120), (ARENA_LEFT - 14, GOAL_TOP, GOAL_WIDTH, GOAL_HEIGHT))
    pygame.draw.rect(screen, BLUE, (ARENA_LEFT - 14, GOAL_TOP, GOAL_WIDTH, GOAL_HEIGHT), 4)
    # Right goal (P2 defends, P1 scores here)
    pygame.draw.rect(screen, (120, 30, 15), (ARENA_RIGHT - 16, GOAL_TOP, GOAL_WIDTH, GOAL_HEIGHT))
    pygame.draw.rect(screen, RED, (ARENA_RIGHT - 16, GOAL_TOP, GOAL_WIDTH, GOAL_HEIGHT), 4)

def draw_hud(team1_name, team2_name, s1, s2, time_left, golden_goal):
    header_y = 46

    t1_surf = font_md.render(f"{team1_name}: {s1}", True, BLUE)
    t1_rect = t1_surf.get_rect(midleft=(ARENA_LEFT + 20, header_y))
    pygame.draw.rect(screen, (15, 25, 20), t1_rect.inflate(24, 10), border_radius=8)
    screen.blit(t1_surf, t1_rect)

    t2_surf = font_md.render(f"{team2_name}: {s2}", True, RED)
    t2_rect = t2_surf.get_rect(midright=(ARENA_RIGHT - 20, header_y))
    pygame.draw.rect(screen, (15, 25, 20), t2_rect.inflate(24, 10), border_radius=8)
    screen.blit(t2_surf, t2_rect)

    if golden_goal:
        timer_surf = font_md.render("GOLDEN GOAL!", True, YELLOW)
    else:
        mins = max(0, int(time_left)) // 60
        secs = max(0, int(time_left)) % 60
        color = RED if time_left <= 10 else CYAN
        timer_surf = font_md.render(f"{mins:02}:{secs:02}", True, color)
    timer_rect = timer_surf.get_rect(center=(WIDTH // 2, header_y))
    pygame.draw.rect(screen, (15, 25, 20), timer_rect.inflate(28, 10), border_radius=8)
    screen.blit(timer_surf, timer_rect)

    # Aesthetic bottom control pills tucked in the bottom corners
    p1_ctrl = font_sm.render("P1: Arrows + Enter", True, WHITE)
    p1_rect = p1_ctrl.get_rect(bottomleft=(ARENA_LEFT + 14, ARENA_BOTTOM - 8))
    p1_bg = pygame.Surface(p1_rect.inflate(20, 8).size, pygame.SRCALPHA)
    pygame.draw.rect(p1_bg, (15, 25, 20, 175), p1_bg.get_rect(), border_radius=12)
    pygame.draw.rect(p1_bg, (*BLUE, 210), p1_bg.get_rect(), 2, border_radius=12)
    screen.blit(p1_bg, p1_rect.inflate(20, 8).topleft)
    screen.blit(p1_ctrl, p1_rect)

    p2_ctrl = font_sm.render("P2: WASD + Space", True, WHITE)
    p2_rect = p2_ctrl.get_rect(bottomright=(ARENA_RIGHT - 14, ARENA_BOTTOM - 8))
    p2_bg = pygame.Surface(p2_rect.inflate(20, 8).size, pygame.SRCALPHA)
    pygame.draw.rect(p2_bg, (15, 25, 20, 175), p2_bg.get_rect(), border_radius=12)
    pygame.draw.rect(p2_bg, (*RED, 210), p2_bg.get_rect(), 2, border_radius=12)
    screen.blit(p2_bg, p2_rect.inflate(20, 8).topleft)
    screen.blit(p2_ctrl, p2_rect)

def draw_player(player, has_ball):
    x, y = int(player["pos"][0]), int(player["pos"][1])

    if player["stun_timer"] > 0:
        pygame.draw.circle(screen, ORANGE, (x, y), PLAYER_RADIUS + 8, 3)
    elif has_ball:
        pygame.draw.circle(screen, YELLOW, (x, y), PLAYER_RADIUS + 7, 3)
    elif player["dash_cd"] == 0:
        pygame.draw.circle(screen, WHITE, (x, y), PLAYER_RADIUS + 5, 2)

    body_color = GRAY if player["stun_timer"] > 0 and (player["stun_timer"] % 6 < 3) else player["color"]
    pygame.draw.circle(screen, body_color, (x, y), PLAYER_RADIUS)
    pygame.draw.circle(screen, BLACK, (x, y), PLAYER_RADIUS, 2)

    fx = int(x + player["dir"][0] * (PLAYER_RADIUS - 6))
    fy = int(y + player["dir"][1] * (PLAYER_RADIUS - 6))
    pygame.draw.circle(screen, WHITE, (fx, fy), 4)

    if player["charging"] and has_ball:
        ratio = min(1.0, player["charge"] / MAX_CHARGE_FRAMES)
        bar_w, bar_h = 46, 7
        bx, by = x - bar_w // 2, y + PLAYER_RADIUS + 10
        pygame.draw.rect(screen, BLACK, (bx, by, bar_w, bar_h))
        bar_color = YELLOW if ratio < 0.85 else RED
        pygame.draw.rect(screen, bar_color, (bx, by, int(bar_w * ratio), bar_h))

def draw_ball(ball):
    for i, pos in enumerate(ball["trail"]):
        radius = max(2, int(BALL_RADIUS * (i + 1) / (len(ball["trail"]) + 2)))
        pygame.draw.circle(screen, ORANGE, (int(pos[0]), int(pos[1])), radius)
    pygame.draw.circle(screen, YELLOW, (int(ball["pos"][0]), int(ball["pos"][1])), BALL_RADIUS)
    pygame.draw.circle(screen, BLACK, (int(ball["pos"][0]), int(ball["pos"][1])), BALL_RADIUS, 2)

# ---------- End Screen ----------
def end_game_screen(team1_name, team2_name, s1, s2):
    if s1 > s2:
        winner_text, winner_color = f"{team1_name} WINS!", (10, 70, 200)
    elif s2 > s1:
        winner_text, winner_color = f"{team2_name} WINS!", (200, 45, 0)
    else:
        winner_text, winner_color = "IT'S A DRAW!", (180, 120, 0)

    while True:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_r:
                    return True
                elif event.key in (pygame.K_q, pygame.K_ESCAPE):
                    pygame.quit()
                    sys.exit()

        if background_start:
            screen.blit(background_start, (0, 0))
        else:
            screen.fill(WHITE)

        win_surf = font_xl.render(winner_text, True, winner_color)
        score_surf = font_md.render(f"{team1_name}: {s1}   |   {team2_name}: {s2}", True, (25, 25, 35))
        hint_surf = font_sm.render("Press R for Rematch   |   Press Q to Quit", True, (15, 75, 95))

        screen.blit(win_surf, (WIDTH // 2 - win_surf.get_width() // 2, HEIGHT // 3 + 25))
        screen.blit(score_surf, (WIDTH // 2 - score_surf.get_width() // 2, HEIGHT // 2 + 30))
        screen.blit(hint_surf, (WIDTH // 2 - hint_surf.get_width() // 2, HEIGHT // 2 + 100))

        pygame.display.flip()
        clock.tick(60)

# ---------- Gameplay Logic ----------
def update_player(player, dx, dy, action_held, player_id, ball, particles):
    if player["dash_cd"] > 0:
        player["dash_cd"] -= 1
    if player["stun_timer"] > 0:
        player["stun_timer"] -= 1
        player["charging"] = False
        player["charge"] = 0
        player["pos"][0] += player["vel"][0]
        player["pos"][1] += player["vel"][1]
        player["vel"][0] *= 0.85
        player["vel"][1] *= 0.85
        clamp_player(player["pos"])
        return

    if dx != 0 or dy != 0:
        length = math.hypot(dx, dy)
        dx /= length
        dy /= length
        player["dir"] = [dx, dy]

    if ball["holder"] == player_id:
        if action_held:
            player["charging"] = True
            player["charge"] = min(MAX_CHARGE_FRAMES, player["charge"] + 1)
        elif player["charging"]:
            ratio = player["charge"] / MAX_CHARGE_FRAMES
            kick_speed = MIN_KICK_SPEED + ratio * (MAX_KICK_SPEED - MIN_KICK_SPEED)
            ball["holder"] = None
            ball["vel"] = [player["dir"][0] * kick_speed, player["dir"][1] * kick_speed]
            ball["pickup_cd"] = PICKUP_COOLDOWN
            player["charging"] = False
            player["charge"] = 0
            spawn_particles(particles, ball["pos"][0], ball["pos"][1], YELLOW, count=10, speed_range=(1, 5))
    else:
        player["charging"] = False
        player["charge"] = 0
        if action_held and player["dash_cd"] == 0:
            player["dash_timer"] = DASH_DURATION
            player["dash_cd"] = DASH_COOLDOWN
            spawn_particles(particles, player["pos"][0], player["pos"][1], WHITE, count=8, speed_range=(1, 4))

    base_speed = PLAYER_SPEED * (0.7 if player["charging"] else 1.0)
    speed = DASH_SPEED if player["dash_timer"] > 0 else base_speed
    player["pos"][0] += dx * speed
    player["pos"][1] += dy * speed
    clamp_player(player["pos"])

    if player["dash_timer"] > 0:
        player["dash_timer"] -= 1

def resolve_player_collision(p1, p2, ball, particles):
    dx = p1["pos"][0] - p2["pos"][0]
    dy = p1["pos"][1] - p2["pos"][1]
    dist = math.hypot(dx, dy)
    min_dist = PLAYER_RADIUS * 2

    if dist < min_dist and dist > 0:
        nx, ny = dx / dist, dy / dist
        overlap = (min_dist - dist) / 2
        p1["pos"][0] += nx * overlap
        p1["pos"][1] += ny * overlap
        p2["pos"][0] -= nx * overlap
        p2["pos"][1] -= ny * overlap

        if p1["dash_timer"] > 0 and ball["holder"] == "p2":
            ball["holder"] = "p1"
            ball["pickup_cd"] = 20
            p2["stun_timer"] = STUN_DURATION
            p2["vel"] = [-nx * 10, -ny * 10]
            spawn_particles(particles, p2["pos"][0], p2["pos"][1], RED, count=14)
        elif p2["dash_timer"] > 0 and ball["holder"] == "p1":
            ball["holder"] = "p2"
            ball["pickup_cd"] = 20
            p1["stun_timer"] = STUN_DURATION
            p1["vel"] = [nx * 10, ny * 10]
            spawn_particles(particles, p1["pos"][0], p1["pos"][1], BLUE, count=14)

        clamp_player(p1["pos"])
        clamp_player(p2["pos"])

def update_ball(ball, p1, p2):
    if ball["pickup_cd"] > 0:
        ball["pickup_cd"] -= 1

    if ball["holder"] == "p1":
        ball["pos"][0] = p1["pos"][0] + p1["dir"][0] * (PLAYER_RADIUS + BALL_RADIUS - 2)
        ball["pos"][1] = p1["pos"][1] + p1["dir"][1] * (PLAYER_RADIUS + BALL_RADIUS - 2)
        ball["vel"] = [0.0, 0.0]
        ball["trail"].clear()
    elif ball["holder"] == "p2":
        ball["pos"][0] = p2["pos"][0] + p2["dir"][0] * (PLAYER_RADIUS + BALL_RADIUS - 2)
        ball["pos"][1] = p2["pos"][1] + p2["dir"][1] * (PLAYER_RADIUS + BALL_RADIUS - 2)
        ball["vel"] = [0.0, 0.0]
        ball["trail"].clear()
    else:
        speed = math.hypot(ball["vel"][0], ball["vel"][1])
        if speed > 8:
            ball["trail"].append((ball["pos"][0], ball["pos"][1]))
            if len(ball["trail"]) > 8:
                ball["trail"].pop(0)
        elif ball["trail"]:
            ball["trail"].pop(0)

        ball["pos"][0] += ball["vel"][0]
        ball["pos"][1] += ball["vel"][1]
        ball["vel"][0] *= BALL_FRICTION
        ball["vel"][1] *= BALL_FRICTION

        if ball["pos"][1] <= ARENA_TOP + BALL_RADIUS:
            ball["pos"][1] = ARENA_TOP + BALL_RADIUS
            ball["vel"][1] *= -0.88
        elif ball["pos"][1] >= ARENA_BOTTOM - BALL_RADIUS:
            ball["pos"][1] = ARENA_BOTTOM - BALL_RADIUS
            ball["vel"][1] *= -0.88

        in_goal_y = GOAL_TOP <= ball["pos"][1] <= GOAL_BOTTOM
        if not in_goal_y:
            if ball["pos"][0] <= ARENA_LEFT + BALL_RADIUS:
                ball["pos"][0] = ARENA_LEFT + BALL_RADIUS
                ball["vel"][0] *= -0.88
            elif ball["pos"][0] >= ARENA_RIGHT - BALL_RADIUS:
                ball["pos"][0] = ARENA_RIGHT - BALL_RADIUS
                ball["vel"][0] *= -0.88

        if ball["pickup_cd"] == 0:
            if p1["stun_timer"] == 0 and math.hypot(p1["pos"][0] - ball["pos"][0], p1["pos"][1] - ball["pos"][1]) < PLAYER_RADIUS + BALL_RADIUS + 4:
                ball["holder"] = "p1"
                ball["pickup_cd"] = 10
            elif p2["stun_timer"] == 0 and math.hypot(p2["pos"][0] - ball["pos"][0], p2["pos"][1] - ball["pos"][1]) < PLAYER_RADIUS + BALL_RADIUS + 4:
                ball["holder"] = "p2"
                ball["pickup_cd"] = 10

def show_goal_banner(scorer_name, color):
    banner = font_xl.render(f"GOAL! {scorer_name}", True, color)
    rect = banner.get_rect(center=(WIDTH // 2, (ARENA_TOP + ARENA_BOTTOM) // 2))
    pygame.draw.rect(screen, BLACK, rect.inflate(50, 24), border_radius=12)
    pygame.draw.rect(screen, color, rect.inflate(50, 24), 4, border_radius=12)
    screen.blit(banner, rect)
    pygame.display.flip()
    pygame.time.delay(1100)

def run_match(team1_name, team2_name):
    s1, s2 = 0, 0
    center_y = (ARENA_TOP + ARENA_BOTTOM) // 2
    p1 = make_player(WIDTH // 4, center_y, BLUE, 1.0)
    p2 = make_player(3 * WIDTH // 4, center_y, RED, -1.0)
    ball = make_ball()
    particles = []
    start_ticks = pygame.time.get_ticks()
    golden_goal = False

    while True:
        elapsed = (pygame.time.get_ticks() - start_ticks) / 1000
        time_left = TIME_LIMIT - elapsed
        if time_left <= 0 and s1 == s2:
            golden_goal = True

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()

        keys = pygame.key.get_pressed()

        p1_dx = (1 if keys[pygame.K_RIGHT] else 0) - (1 if keys[pygame.K_LEFT] else 0)
        p1_dy = (1 if keys[pygame.K_DOWN] else 0) - (1 if keys[pygame.K_UP] else 0)
        update_player(p1, p1_dx, p1_dy, keys[pygame.K_RETURN], "p1", ball, particles)

        p2_dx = (1 if keys[pygame.K_d] else 0) - (1 if keys[pygame.K_a] else 0)
        p2_dy = (1 if keys[pygame.K_s] else 0) - (1 if keys[pygame.K_w] else 0)
        update_player(p2, p2_dx, p2_dy, keys[pygame.K_SPACE], "p2", ball, particles)

        resolve_player_collision(p1, p2, ball, particles)
        update_ball(ball, p1, p2)

        if background_game:
            screen.blit(background_game, (0, 0))
        else:
            draw_fallback_field()

        draw_goals()
        update_and_draw_particles(particles)
        draw_player(p1, ball["holder"] == "p1")
        draw_player(p2, ball["holder"] == "p2")
        draw_ball(ball)
        draw_hud(team1_name, team2_name, s1, s2, time_left, golden_goal)

        in_goal_y = GOAL_TOP <= ball["pos"][1] <= GOAL_BOTTOM
        if in_goal_y and ball["pos"][0] >= ARENA_RIGHT:
            s1 += 1
            spawn_particles(particles, ball["pos"][0], ball["pos"][1], BLUE, count=35, speed_range=(3, 10))
            show_goal_banner(team1_name, BLUE)
            if golden_goal or s1 >= WIN_SCORE:
                return end_game_screen(team1_name, team2_name, s1, s2)
            reset_round(p1, p2, ball)
        elif in_goal_y and ball["pos"][0] <= ARENA_LEFT:
            s2 += 1
            spawn_particles(particles, ball["pos"][0], ball["pos"][1], RED, count=35, speed_range=(3, 10))
            show_goal_banner(team2_name, RED)
            if golden_goal or s2 >= WIN_SCORE:
                return end_game_screen(team1_name, team2_name, s1, s2)
            reset_round(p1, p2, ball)

        if not golden_goal and time_left <= 0 and s1 != s2:
            return end_game_screen(team1_name, team2_name, s1, s2)

        pygame.display.flip()
        clock.tick(60)

def main():
    team1_name, team2_name = opening_screen()
    while run_match(team1_name, team2_name):
        pass

if __name__ == "__main__":
    main()
