# -*- coding: utf-8 -*-
"""Zajedničke funkcije višefaktorskog laboratorija (14.12.2026 11:02): sigmoid, log-gubitak,
L2 logistička regresija s pomakom i gradient boosting (Newtonova stabla na histogramima). Samo numpy."""
import numpy as np
import pandas as pd


def sig(x):
    return 1.0 / (1.0 + np.exp(-x))


def logit(p):
    p = np.clip(p, 1e-4, 1 - 1e-4)
    return np.log(p / (1 - p))


def ll_vec(p, y):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def fit_logit(X, off, y, lam, iters=60):
    k = X.shape[1]
    beta = np.zeros(k)
    for _ in range(iters):
        mu = sig(off + X @ beta)
        w = mu * (1 - mu)
        grad = X.T @ (y - mu) - lam * beta
        H = (X * w[:, None]).T @ X + lam * np.eye(k)
        step = np.linalg.solve(H, grad)
        beta += step
        if np.max(np.abs(step)) < 1e-8:
            break
    return beta


# ── Gradient boosting (Newtonova stabla na histogramima), polazi od cijene ───────────────────────
class GBM:
    def __init__(self, depth=3, lr=0.05, lam=20.0, min_hess=20.0, subsample=0.7, colsample=0.8, bins=32, seed=7):
        self.depth, self.lr, self.lam, self.min_hess = depth, lr, lam, min_hess
        self.sub, self.col, self.bins = subsample, colsample, bins
        self.rng = np.random.default_rng(seed)
        self.trees = []

    def fit_bins(self, X):
        self.edges = []
        for j in range(X.shape[1]):
            v = X[:, j]
            q = np.unique(np.quantile(v, np.linspace(0, 1, self.bins + 1)[1:-1]))
            self.edges.append(q)
        self.B = max(len(e) for e in self.edges) + 1

    def binize(self, X):
        Xb = np.empty(X.shape, dtype=np.int32)
        for j, e in enumerate(self.edges):
            Xb[:, j] = np.searchsorted(e, X[:, j], side="right")
        return Xb

    def _tree(self, Xb, g, h, rows, feats):
        F = len(feats)
        offs = (np.arange(F) * self.B)[None, :]
        nodes = []

        def grow(r, dep):
            Gt, Ht = g[r].sum(), h[r].sum()
            node = {"leaf": True, "v": -Gt / (Ht + self.lam)}
            nodes.append(node)
            if dep >= self.depth or Ht < 2 * self.min_hess:
                return len(nodes) - 1
            sub = Xb[np.ix_(r, feats)] + offs
            Gh = np.bincount(sub.ravel(), weights=np.repeat(g[r], F), minlength=F * self.B).reshape(F, self.B)
            Hh = np.bincount(sub.ravel(), weights=np.repeat(h[r], F), minlength=F * self.B).reshape(F, self.B)
            GL, HL = np.cumsum(Gh, axis=1)[:, :-1], np.cumsum(Hh, axis=1)[:, :-1]
            GR, HR = Gt - GL, Ht - HL
            ok = (HL >= self.min_hess) & (HR >= self.min_hess)
            gain = np.where(ok, GL ** 2 / (HL + self.lam) + GR ** 2 / (HR + self.lam) - Gt ** 2 / (Ht + self.lam), -1.0)
            fi, bi = np.unravel_index(np.argmax(gain), gain.shape)
            if gain[fi, bi] <= 1e-9:
                return len(nodes) - 1
            j = feats[fi]
            left = Xb[r, j] <= bi
            me = len(nodes) - 1
            node.update({"leaf": False, "f": j, "t": bi, "gain": float(gain[fi, bi])})
            node["l"] = grow(r[left], dep + 1)
            node["r"] = grow(r[~left], dep + 1)
            return me

        grow(rows, 0)
        return nodes

    @staticmethod
    def _pred(nodes, Xb):
        out = np.zeros(len(Xb))
        stack = [(0, np.arange(len(Xb)))]
        while stack:
            k, r = stack.pop()
            n = nodes[k]
            if n["leaf"]:
                out[r] = n["v"]
                continue
            go = Xb[r, n["f"]] <= n["t"]
            stack.append((n["l"], r[go]))
            stack.append((n["r"], r[~go]))
        return out

    def fit(self, X, y, init, Xv=None, yv=None, initv=None, max_rounds=800, patience=60, fixed_rounds=None):
        self.fit_bins(X)
        Xb = self.binize(X)
        Fm = init.copy()
        n, k = X.shape
        if Xv is not None:
            Xvb = self.binize(Xv)
            Fv = initv.copy()
        best, best_i, hist = 1e9, 0, []
        rounds = fixed_rounds or max_rounds
        self.trees = []
        for t in range(rounds):
            p = sig(Fm)
            g, h = p - y, p * (1 - p)
            rows = np.sort(self.rng.choice(n, int(self.sub * n), replace=False))
            feats = np.sort(self.rng.choice(k, max(1, int(self.col * k)), replace=False))
            tree = self._tree(Xb, g, h, rows, feats)
            self.trees.append(tree)
            Fm += self.lr * self._pred(tree, Xb)
            if Xv is not None:
                Fv += self.lr * self._pred(tree, Xvb)
                v = ll_vec(sig(Fv), yv).mean()
                hist.append(v)
                if v < best - 1e-7:
                    best, best_i = v, t + 1
                elif t + 1 - best_i >= patience and fixed_rounds is None:
                    break
        self.best_rounds = best_i if Xv is not None else rounds
        self.val_ll = best
        return self

    def margin(self, X, rounds=None):
        Xb = self.binize(X)
        out = np.zeros(len(X))
        for tree in self.trees[: (rounds or len(self.trees))]:
            out += self.lr * self._pred(tree, Xb)
        return out

    def importance(self, names):
        imp = np.zeros(len(names))
        for tree in self.trees:
            for n in tree:
                if not n["leaf"]:
                    imp[n["f"]] += n["gain"]
        return pd.Series(imp / max(imp.sum(), 1e-12), index=names).sort_values(ascending=False)


