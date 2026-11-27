"""Snake - swipe / arrow keys / gamepad D-pad."""
import json
import os
import random

import pygame

from microos.launcher.appbase import App as BaseApp
from microos.store.catalog import app_data_dir

DIRS = {"up": (0, -1), "down": (0, 1), "left": (-1, 0), "right": (1, 0)}


class App(BaseApp):
    def __init__(self, shell, info):
        super().__init__(shell, info)
        self.best_path = os.path.join(app_data_dir("snake"), "best.json")
        try:
            self.best = json.load(open(self.best_path)).get("best", 0)
        except (OSError, ValueError):
            self.best = 0
        self.state = "ready"
        self.grid = None

    def reset(self, cols, rows):
        self.cols, self.rows = cols, rows
        cx, cy = cols // 2, rows // 2
        self.snake = [(cx - i, cy) for i in range(3)]
        self.dir = (1, 0)
        self.next_dir = (1, 0)
        self.score = 0
        self.food = self.place()
        self.step_at = 0

    def place(self):
        free = [(x, y) for x in range(self.cols) for y in range(self.rows) if (x, y) not in self.snake]
        return random.choice(free) if free else None

    def pause(self):
        if self.state == "playing":
            self.state = "paused"

    def turn(self, d):
        if (d[0] + self.dir[0], d[1] + self.dir[1]) != (0, 0):
            self.next_dir = d

    def draw(self, ui, rect):
        t = ui.t
        content, _ = self.header(ui, rect, "Snake", subtitle="Score %d · Best %d" % (getattr(self, "score", 0), self.best))
        cell = max(ui.dp(14), min(content.w, content.h) // 18)
        cols, rows = max(8, (content.w - ui.dp(8)) // cell), max(8, (content.h - ui.dp(8)) // cell)
        if self.grid != (cols, rows):
            self.grid = (cols, rows)
            self.reset(cols, rows)
            self.state = "ready"
        board = pygame.Rect(0, 0, cols * cell, rows * cell)
        board.center = content.center
        pygame.draw.rect(ui.surf, t["surface"], board, border_radius=ui.dp(8))
        for k in ui.keys:
            if k.key in DIRS:
                self.turn(DIRS[k.key])
                if self.state != "playing":
                    self.state = "playing"
            elif k.key in ("enter", "space"):
                self.state = "playing" if self.state != "playing" else "paused"
                if self.state == "playing" and getattr(self, "dead", False):
                    self.reset(cols, rows)
                    self.dead = False
        ui.keys = [k for k in ui.keys if k.key not in DIRS and k.key not in ("enter", "space")]
        ui.region("snake:board", content, drag=True)
        if ui.released and ui.active == "snake:board":
            dx, dy = ui.px - ui.press_x, ui.py - ui.press_y
            if max(abs(dx), abs(dy)) > ui.dp(20):
                self.turn(((dx > 0) - (dx < 0), 0) if abs(dx) > abs(dy) else (0, (dy > 0) - (dy < 0)))
                if self.state == "ready":
                    self.state = "playing"
            elif self.state != "playing":
                if getattr(self, "dead", False):
                    self.reset(cols, rows)
                    self.dead = False
                self.state = "playing"
        if self.state == "playing" and ui.now >= self.step_at:
            self.step_at = ui.now + max(0.07, 0.16 - self.score * 0.003)
            self.dir = self.next_dir
            hx, hy = self.snake[0]
            nh = ((hx + self.dir[0]) % cols, (hy + self.dir[1]) % rows)
            if nh in self.snake[:-1]:
                self.state = "over"
                self.dead = True
                if self.score > self.best:
                    self.best = self.score
                    json.dump({"best": self.best}, open(self.best_path, "w"))
            else:
                self.snake.insert(0, nh)
                if nh == self.food:
                    self.score += 1
                    self.food = self.place()
                else:
                    self.snake.pop()
        if self.state == "playing":
            ui.request_tick(self.step_at)
        if self.food:
            fx, fy = self.food
            pygame.draw.circle(ui.surf, t["danger"], (board.x + fx * cell + cell // 2, board.y + fy * cell + cell // 2), cell // 2 - 2)
        for i, (x, y) in enumerate(self.snake):
            col = t["accent"] if i else t["accent2"]
            pygame.draw.rect(ui.surf, col, (board.x + x * cell + 1, board.y + y * cell + 1, cell - 2, cell - 2), border_radius=cell // 3)
        if self.state != "playing":
            msg = {"ready": "Swipe or press an arrow key to start", "paused": "Paused - tap to continue",
                   "over": "Game over - score %d. Tap to play again" % self.score}[self.state]
            ui.rect(pygame.Rect(board.x, board.centery - ui.dp(22), board.w, ui.dp(44)), (0, 0, 0, 160))
            ui.label(msg, board.centerx, board.centery, 14, (255, 255, 255), True, anchor="c", maxw=board.w - ui.dp(10))
