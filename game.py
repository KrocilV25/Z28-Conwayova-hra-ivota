
import pygame
import sys
import random
from collections import Counter

# ============================================================
# INITIALIZATION
# ============================================================

pygame.init()

WIDTH, HEIGHT = 1100, 750

screen = pygame.display.set_mode(
    (WIDTH, HEIGHT),
    pygame.RESIZABLE
)

pygame.display.set_caption("Conway's Game of Life - Editor")

clock = pygame.time.Clock()

FONT = pygame.font.SysFont("consolas", 15)
TITLE_FONT = pygame.font.SysFont("consolas", 22)

# ============================================================
# COLORS
# ============================================================

BACKGROUND = (13, 16, 23)
GRID_COLOR = (35, 40, 50)
CELL_COLOR = (80, 220, 140)
TEXT_COLOR = (230, 235, 245)
PANEL_COLOR = (23, 28, 38)
ACCENT = (100, 170, 255)
SELECTION_COLOR = (90, 150, 255)
SELECTION_FILL = (65, 110, 200, 55)

# ============================================================
# SETTINGS
# ============================================================

CELL_SIZE = 20

MIN_ZOOM = 3
MAX_ZOOM = 80

camera_x = WIDTH / 2
camera_y = HEIGHT / 2

cells = set()

generation = 0
speed = 10

running = False
accumulator = 0.0

# ============================================================
# MOUSE STATE
# ============================================================

panning = False
painting = False

selecting = False
moving_selection = False

last_mouse = (0, 0)
last_cell = None

selection_start = None
selection_rect = None

move_cells = set()
move_offset = (0, 0)
move_origin = None

# ============================================================
# CLIPBOARD
# ============================================================

clipboard = set()

# ============================================================
# WORLD COORDINATES
# ============================================================

def screen_to_world(mx, my):
    return (
        int((mx - camera_x) // CELL_SIZE),
        int((my - camera_y) // CELL_SIZE)
    )


def world_to_screen(x, y):
    return (
        camera_x + x * CELL_SIZE,
        camera_y + y * CELL_SIZE
    )


def visible_bounds():
    width, height = screen.get_size()

    min_x = int((-camera_x) // CELL_SIZE)
    max_x = int((width - camera_x) // CELL_SIZE)

    min_y = int((65 - camera_y) // CELL_SIZE)
    max_y = int((height - 32 - camera_y) // CELL_SIZE)

    return min_x, max_x, min_y, max_y


def remove_outside_cells():
    min_x, max_x, min_y, max_y = visible_bounds()

    cells.intersection_update(
        (x, y)
        for x, y in cells
        if min_x <= x <= max_x
        and min_y <= y <= max_y
    )


# ============================================================
# SELECTION
# ============================================================

def make_selection(a, b):
    return (
        min(a[0], b[0]),
        min(a[1], b[1]),
        max(a[0], b[0]),
        max(a[1], b[1])
    )


def cells_in_selection(rect):
    if rect is None:
        return set()

    x1, y1, x2, y2 = rect

    return {
        (x, y)
        for x, y in cells
        if x1 <= x <= x2 and y1 <= y <= y2
    }


def delete_selection():
    global selection_rect

    if selection_rect is None:
        return

    selected = cells_in_selection(selection_rect)
    cells.difference_update(selected)

    selection_rect = None


def copy_selection(cut=False):
    global clipboard

    if selection_rect is None:
        return

    x1, y1, x2, y2 = selection_rect

    selected = cells_in_selection(selection_rect)

    clipboard = {
        (x - x1, y - y1)
        for x, y in selected
    }

    if cut:
        cells.difference_update(selected)


def paste_selection():
    global selection_rect

    if not clipboard:
        return

    mx, my = pygame.mouse.get_pos()

    origin_x, origin_y = screen_to_world(mx, my)

    pasted = {
        (origin_x + x, origin_y + y)
        for x, y in clipboard
    }

    min_x = min(x for x, y in clipboard)
    max_x = max(x for x, y in clipboard)
    min_y = min(y for x, y in clipboard)
    max_y = max(y for x, y in clipboard)

    min_vx, max_vx, min_vy, max_vy = visible_bounds()

    pasted = {
        (x, y)
        for x, y in pasted
        if min_vx <= x <= max_vx
        and min_vy <= y <= max_vy
    }

    cells.update(pasted)

    selection_rect = (
        origin_x,
        origin_y,
        origin_x + max_x,
        origin_y + max_y
    )


# ============================================================
# SIMULATION
# ============================================================

def update_simulation():
    global cells, generation

    neighbors = Counter()

    for x, y in cells:

        neighbors[(x - 1, y - 1)] += 1
        neighbors[(x, y - 1)] += 1
        neighbors[(x + 1, y - 1)] += 1

        neighbors[(x - 1, y)] += 1
        neighbors[(x + 1, y)] += 1

        neighbors[(x - 1, y + 1)] += 1
        neighbors[(x, y + 1)] += 1
        neighbors[(x + 1, y + 1)] += 1

    new_cells = set()

    for position, count in neighbors.items():

        if count == 3:
            new_cells.add(position)

        elif count == 2 and position in cells:
            new_cells.add(position)

    cells = new_cells

    remove_outside_cells()

    generation += 1


def clear_world():
    global generation, accumulator, selection_rect

    cells.clear()

    generation = 0
    accumulator = 0

    selection_rect = None


def random_world():
    global generation, accumulator, selection_rect

    cells.clear()

    for _ in range(500):
        cells.add((
            random.randint(-40, 40),
            random.randint(-25, 25)
        ))

    generation = 0
    accumulator = 0

    selection_rect = None

    remove_outside_cells()


# ============================================================
# CAMERA AND ZOOM
# ============================================================

def zoom_at(mx, my, factor):
    global CELL_SIZE, camera_x, camera_y

    old_size = CELL_SIZE

    new_size = max(
        MIN_ZOOM,
        min(MAX_ZOOM, round(old_size * factor))
    )

    if new_size == old_size:
        return

    world_x = (mx - camera_x) / old_size
    world_y = (my - camera_y) / old_size

    CELL_SIZE = int(new_size)

    camera_x = mx - world_x * CELL_SIZE
    camera_y = my - world_y * CELL_SIZE

    remove_outside_cells()


# ============================================================
# RENDERING
# ============================================================

def draw_grid():
    screen.fill(BACKGROUND)

    width, height = screen.get_size()

    # Grid
    if CELL_SIZE >= 6:

        start_x = int(camera_x % CELL_SIZE)
        start_y = int(camera_y % CELL_SIZE)

        for x in range(start_x, width, CELL_SIZE):
            pygame.draw.line(
                screen,
                GRID_COLOR,
                (x, 65),
                (x, height - 32)
            )

        for y in range(start_y, height, CELL_SIZE):
            pygame.draw.line(
                screen,
                GRID_COLOR,
                (0, y),
                (width, y)
            )

    # Cells
    for x, y in cells:

        sx, sy = world_to_screen(x, y)

        if (
            sx + CELL_SIZE < 0
            or sy + CELL_SIZE < 65
            or sx > width
            or sy > height - 32
        ):
            continue

        pygame.draw.rect(
            screen,
            CELL_COLOR,
            (
                round(sx) + 1,
                round(sy) + 1,
                max(1, CELL_SIZE - 2),
                max(1, CELL_SIZE - 2)
            )
        )

    # Moving selection preview
    if moving_selection:

        mx, my = pygame.mouse.get_pos()

        target = screen_to_world(mx, my)

        dx = target[0] - move_offset[0]
        dy = target[1] - move_offset[1]

        for x, y in move_cells:

            sx, sy = world_to_screen(x + dx, y + dy)

            pygame.draw.rect(
                screen,
                ACCENT,
                (
                    round(sx) + 1,
                    round(sy) + 1,
                    max(1, CELL_SIZE - 2),
                    max(1, CELL_SIZE - 2)
                )
            )

    # Selection rectangle
    if selection_rect is not None:

        x1, y1, x2, y2 = selection_rect

        sx, sy = world_to_screen(x1, y1)

        rect_width = (x2 - x1 + 1) * CELL_SIZE
        rect_height = (y2 - y1 + 1) * CELL_SIZE

        overlay = pygame.Surface(
            (max(1, round(rect_width)), max(1, round(rect_height))),
            pygame.SRCALPHA
        )

        overlay.fill(SELECTION_FILL)

        screen.blit(
            overlay,
            (round(sx), round(sy))
        )

        pygame.draw.rect(
            screen,
            SELECTION_COLOR,
            (
                round(sx),
                round(sy),
                round(rect_width),
                round(rect_height)
            ),
            2
        )

    draw_interface()


def draw_interface():
    width, height = screen.get_size()

    # Header
    pygame.draw.rect(
        screen,
        PANEL_COLOR,
        (0, 0, width, 65)
    )

    status = "RUNNING" if running else "PAUSED"

    status_color = CELL_COLOR if running else ACCENT

    screen.blit(
        TITLE_FONT.render(
            "CONWAY'S GAME OF LIFE",
            True,
            TEXT_COLOR
        ),
        (15, 7)
    )

    info = (
        f"{status} | Generation: {generation} | "
        f"Population: {len(cells)} | Speed: {speed} gen/s"
    )

    screen.blit(
        FONT.render(info, True, status_color),
        (15, 39)
    )

    # Selection info
    if selection_rect is not None:

        selected_count = len(cells_in_selection(selection_rect))

        selection_info = f"Selected: {selected_count}"

        screen.blit(
            FONT.render(selection_info, True, SELECTION_COLOR),
            (width - 180, 12)
        )

    # Footer
    pygame.draw.rect(
        screen,
        PANEL_COLOR,
        (0, height - 32, width, 32)
    )

    help_text = (
        "SPACE: Play | SHIFT+DRAG: Select | "
        "CTRL+C: Copy | CTRL+V: Paste | "
        "CTRL+X: Cut | DELETE: Remove | "
        "RIGHT DRAG: Pan | SCROLL: Zoom"
    )

    screen.blit(
        FONT.render(help_text, True, TEXT_COLOR),
        (10, height - 24)
    )


# ============================================================
# MAIN LOOP
# ============================================================

while True:

    dt = min(clock.tick(120) / 1000, 0.1)

    for event in pygame.event.get():

        # Exit
        if event.type == pygame.QUIT:
            pygame.quit()
            sys.exit()

        # Window resizing
        elif event.type == pygame.VIDEORESIZE:

            screen = pygame.display.set_mode(
                (event.w, event.h),
                pygame.RESIZABLE
            )

            remove_outside_cells()

        # Keyboard
        elif event.type == pygame.KEYDOWN:

            mods = pygame.key.get_mods()

            if event.key == pygame.K_SPACE:
                running = not running
                accumulator = 0

            elif event.key == pygame.K_c and not (mods & pygame.KMOD_CTRL):
                clear_world()
                running = False

            elif event.key == pygame.K_r:
                random_world()
                running = False

            elif event.key == pygame.K_UP:
                speed = min(speed + 5, 120)

            elif event.key == pygame.K_DOWN:
                speed = max(speed - 5, 1)

            elif event.key == pygame.K_DELETE:
                delete_selection()

            elif event.key == pygame.K_ESCAPE:
                selection_rect = None
                selecting = False
                moving_selection = False

            elif mods & pygame.KMOD_CTRL:

                if event.key == pygame.K_c:
                    copy_selection()

                elif event.key == pygame.K_x:
                    copy_selection(cut=True)

                elif event.key == pygame.K_v:
                    paste_selection()

        # Mouse wheel
        elif event.type == pygame.MOUSEWHEEL:

            mx, my = pygame.mouse.get_pos()

            if event.y > 0:
                zoom_at(mx, my, 1.2)

            elif event.y < 0:
                zoom_at(mx, my, 1 / 1.2)

        # Mouse down
        elif event.type == pygame.MOUSEBUTTONDOWN:

            if event.button == 1:

                position = screen_to_world(*event.pos)

                mods = pygame.key.get_mods()

                if mods & pygame.KMOD_SHIFT:

                    selecting = True
                    selection_start = position

                    selection_rect = make_selection(
                        position,
                        position
                    )

                elif selection_rect is not None:

                    x1, y1, x2, y2 = selection_rect

                    if (
                        x1 <= position[0] <= x2
                        and y1 <= position[1] <= y2
                    ):

                        move_cells = cells_in_selection(selection_rect)

                        move_origin = selection_rect

                        cells.difference_update(move_cells)

                        move_offset = (
                            position[0] - x1,
                            position[1] - y1
                        )

                        moving_selection = True

                    else:

                        cells.symmetric_difference_update({position})

                        painting = position in cells
                        last_cell = position

                else:

                    if position in cells:
                        cells.remove(position)
                        painting = False
                    else:
                        cells.add(position)
                        painting = True

                    last_cell = position

            elif event.button == 3:

                panning = True
                last_mouse = event.pos

        # Mouse up
        elif event.type == pygame.MOUSEBUTTONUP:

            if event.button == 1:

                if selecting:
                    selecting = False

                if moving_selection:

                    mx, my = pygame.mouse.get_pos()

                    target = screen_to_world(mx, my)

                    dx = target[0] - move_offset[0]
                    dy = target[1] - move_offset[1]

                    moved = {
                        (x + dx, y + dy)
                        for x, y in move_cells
                    }

                    cells.update(moved)

                    if move_origin is not None:

                        x1, y1, x2, y2 = move_origin

                        selection_rect = (
                            x1 + dx,
                            y1 + dy,
                            x2 + dx,
                            y2 + dy
                        )

                    moving_selection = False
                    move_cells = set()
                    move_origin = None

                    remove_outside_cells()

                painting = False
                last_cell = None

            elif event.button == 3:
                panning = False

        # Mouse movement
        elif event.type == pygame.MOUSEMOTION:

            if panning:

                dx = event.pos[0] - last_mouse[0]
                dy = event.pos[1] - last_mouse[1]

                camera_x += dx
                camera_y += dy

                last_mouse = event.pos

                remove_outside_cells()

            elif selecting:

                current = screen_to_world(*event.pos)

                selection_rect = make_selection(
                    selection_start,
                    current
                )

            elif painting:

                position = screen_to_world(*event.pos)

                if position != last_cell:
                    cells.add(position)
                    last_cell = position

    # ========================================================
    # SIMULATION UPDATE
    # ========================================================

    if running:

        accumulator += dt

        interval = 1.0 / speed

        while accumulator >= interval:

            update_simulation()
            accumulator -= interval

    else:
        accumulator = 0

    # ========================================================
    # DRAW
    # ========================================================

    draw_grid()

    pygame.display.flip()
