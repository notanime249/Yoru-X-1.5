#!/usr/bin/env python3
"""Build files/YoruX_fixed.lua from files/YoruX_unobfuscated.lua.

Run from the repo root:  python3 build_obf.py
The output is the Yoru X protected loader (encoded string + decoder), and
the same bytes are copied to YoruX.lua at the repo root, which is the
loadstring target.
"""
import random
import secrets
import string
import sys
from pathlib import Path

from obf_tool import ALPHA, MOD, decode, encode

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "files" / "YoruX_unobfuscated.lua"
OUT = ROOT / "files" / "YoruX_fixed.lua"
MIRROR = ROOT / "YoruX.lua"
CHUNK = 400
CHUNK_PREFIX = "c"

SHOW_ERR_BODY = r'''local function _yxShowErr(msg)
    msg = tostring(msg)
    %(PCALL)s(function() %(WARN)s("loader: " .. msg) end)
    %(PCALL)s(function()
        local pl = game:GetService("Players").LocalPlayer
        local pg = pl and pl:WaitForChild("PlayerGui", 10)
        if not pg then return end
        for _, g in ipairs(pg:GetChildren()) do if g.Name == "UiErr" then g:Destroy() end end
        local g = Instance.new("ScreenGui")
        g.Name = "UiErr"
        g.ResetOnSpawn = false
        g.IgnoreGuiInset = true
        g.DisplayOrder = 2147483647
        g.Parent = pg
        local f = Instance.new("Frame")
        f.Size = UDim2.new(0, 640, 0, 170)
        f.Position = UDim2.new(0.5, -320, 0.5, -85)
        f.BackgroundColor3 = Color3.fromRGB(20, 20, 22)
        f.BorderSizePixel = 0
        f.Parent = g
        local c = Instance.new("UICorner")
        c.CornerRadius = UDim.new(0, 12)
        c.Parent = f
        local t = Instance.new("TextLabel")
        t.BackgroundTransparency = 1
        t.Position = UDim2.fromOffset(16, 12)
        t.Size = UDim2.new(1, -32, 1, -24)
        t.Font = Enum.Font.Code
        t.TextSize = 15
        t.TextWrapped = true
        t.TextXAlignment = Enum.TextXAlignment.Left
        t.TextYAlignment = Enum.TextYAlignment.Top
        t.TextColor3 = Color3.fromRGB(255, 120, 120)
        t.Text = "script error:\n" .. msg
        t.Parent = f
    end)
end'''


def unique_names(rng, count):
    letters = string.ascii_letters
    out = set()
    while len(out) < count:
        out.add("z" + "".join(rng.choice(letters) for _ in range(rng.randint(7, 10))))
    return list(out)


def key_expr(rng, key):
    a = rng.randint(100000, 9999999)
    b = rng.randint(100000, 9999999)
    c = (key - a * b) % MOD
    return f"({a} * {b} + {c}) % 2147483647"


def code_list(s):
    return "{" + ", ".join(str(ord(ch)) for ch in s) + "}"


def build(src_bytes):
    rng = random.SystemRandom()
    chunk_name = CHUNK_PREFIX + "".join(rng.choice(string.ascii_lowercase + string.digits) for _ in range(10))
    k1 = rng.randrange(1, MOD)
    k2 = rng.randrange(1, MOD)
    seed = rng.randrange(1, MOD)
    payload, chk = encode(src_bytes, k1, k2, seed)

    (D, B, T, I, LOAD, WARN, PCALL, ALNUM, MAP, SEEDVAR, DATA,
     K1, KSEED, K2, SBOX, INV, RNG, J, HALF, OUT, R1, R2, CHK,
     A, BB, KK1, KK2, X, TEXT, FN, ERR, OK, RUNERR) = unique_names(rng, 33)

    chunks = [payload[i:i + CHUNK] for i in range(0, len(payload), CHUNK)]
    # Every alphabet character is one of !#$%&()*+,-./0-9:;<=>?@A-Z[]^_`a-z{|}~
    # and the alphabet never contains ', \, or a newline, so single quotes are safe.
    payload_block = ",\n".join("'" + c + "'" for c in chunks)

    L = []
    L.append(f"local function {D}({B})")
    L.append(f"    local {T} = {{}}")
    L.append(f"    for {I} = 1, #{B} do {T}[{I}] = string.char({B}[{I}]) end")
    L.append(f"    return table.concat({T})")
    L.append("end")
    L.append("local _yxE = {}")
    L.append('pcall(function() if type(_G) == "table" then _yxE[#_yxE + 1] = _G end end)')
    L.append("pcall(function() _yxE[#_yxE + 1] = getfenv() end)")
    L.append('pcall(function() if type(getgenv) == "function" then _yxE[#_yxE + 1] = getgenv() end end)')
    L.append("local function _yxP(n)")
    L.append("    for _, e in ipairs(_yxE) do local ok, v = pcall(function() return e[n] end) if ok and type(v) == \"function\" then return v end end")
    L.append("    local ok, v = pcall(function() return rawget(getfenv(), n) end)")
    L.append("    if ok and type(v) == \"function\" then return v end")
    L.append("end")
    L.append("local function _yxL()")
    L.append("    local ok, v = pcall(function() return loadstring end)")
    L.append("    if ok and type(v) == \"function\" then return v end")
    L.append("    ok, v = pcall(function() return load end)")
    L.append("    if ok and type(v) == \"function\" then return v end")
    L.append("end")
    L.append(f"local {LOAD} = _yxL() or _yxP({D}({code_list('loadstring')})) or _yxP({D}({code_list('load')}))")
    L.append(f"local {WARN} = _yxP({D}({code_list('warn')})) or function() end")
    L.append("local okW, litW = pcall(function() return warn end)")
    L.append(f'if okW and type(litW) == "function" then {WARN} = litW end')
    L.append("local okP, litP = pcall(function() return pcall end)")
    L.append(f'local {PCALL} = (okP and type(litP) == "function" and litP) or _yxP({D}({code_list("pcall")}))')
    L.append(f'if not {LOAD} or not {PCALL} then {WARN}({D}({code_list("script loader error")})) return end')
    L.append(SHOW_ERR_BODY % {"PCALL": PCALL, "WARN": WARN})
    L.append(f"local {ALNUM} = {{{', '.join(str(c) for c in ALPHA)}}}")
    L.append(f"local {MAP} = {{}}")
    L.append(f"for {I} = 1, #{ALNUM} do {MAP}[string.char({ALNUM}[{I}])] = {I} - 1 end")
    L.append(f"local {SEEDVAR} = 0")
    L.append(f"for {I} = 1, 4 do {SEEDVAR} = ({SEEDVAR} * 31 + {I}) % 97 end")
    L.append(f"local {DATA} = table.concat({{")
    L.append(payload_block)
    L.append("})")
    L.append(f"local {K1} = {key_expr(rng, k1)}")
    L.append(f"local {KSEED} = {key_expr(rng, seed)}")
    L.append(f"local {K2} = {key_expr(rng, k2)}")
    L.append(f"local {SBOX}, {INV} = {{}}, {{}}")
    L.append(f"for {I} = 0, 255 do {SBOX}[{I}] = {I} end")
    L.append(f"local {RNG} = {KSEED} + ({SEEDVAR} - {SEEDVAR})")
    L.append(f"for {I} = 256, 2, -1 do")
    L.append(f"    {RNG} = ({RNG} * 48271 + 12345) % 2147483647")
    L.append(f"    local {J} = math.floor({RNG} / 65536) % {I}")
    L.append(f"    {SBOX}[{I} - 1], {SBOX}[{J}] = {SBOX}[{J}], {SBOX}[{I} - 1]")
    L.append("end")
    L.append(f"for {I} = 0, 255 do {INV}[{SBOX}[{I}]] = {I} end")
    L.append(f"local {HALF} = math.floor(#{DATA} / 2)")
    L.append(f"local {OUT} = {{}}")
    L.append(f"local {R1}, {R2}, {CHK} = {K1}, {K2}, 0")
    L.append(f"for {I} = 1, {HALF} do")
    L.append(f"    local {A} = {MAP}[{DATA}:sub({I} * 2 - 1, {I} * 2 - 1)]")
    L.append(f"    local {BB} = {MAP}[{DATA}:sub({I} * 2, {I} * 2)]")
    L.append(f'    if not {A} or not {BB} then _yxShowErr("data error") return end')
    L.append(f"    {R1} = ({R1} * 48271 + 12345) % 2147483647")
    L.append(f"    {R2} = ({R2} * 16807 + 12345) % 2147483647")
    L.append(f"    local {KK1} = math.floor({R1} / 65536) % 256")
    L.append(f"    local {KK2} = math.floor({R2} / 65536) % 256")
    L.append(f"    local {X} = {A} * 90 + {BB}")
    L.append(f"    {X} = ({X} - {KK2}) % 256")
    L.append(f"    {X} = {INV}[{X}]")
    L.append(f"    {X} = ({X} - {KK1} - ({I} % 251)) % 256")
    L.append(f"    {CHK} = ({CHK} * 131 + {X}) % 2147483647")
    L.append(f"    {OUT}[{I}] = string.char({X})")
    L.append("end")
    L.append(f'if {CHK} ~= {chk} then _yxShowErr("data error") return end')
    L.append(f"local {TEXT} = table.concat({OUT})")
    L.append(f"local {FN}, {ERR} = {LOAD}({TEXT}, {D}({code_list(chunk_name)}))")
    L.append(f'if not {FN} then _yxShowErr("load error: " .. tostring({ERR})) return end')
    L.append(f"local {OK}, {RUNERR} = {PCALL}({FN})")
    L.append(f'if not {OK} then _yxShowErr("run error: " .. tostring({RUNERR})) end')
    return "\n".join(L) + "\n", (k1, k2, seed, chk, payload)


def main():
    if not SRC.is_file():
        sys.exit(f"missing source: {SRC}")
    src = SRC.read_bytes()
    text, (k1, k2, seed, chk, payload) = build(src)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(text, encoding="utf-8")
    MIRROR.write_text(text, encoding="utf-8")

    # Self-check: decode the payload that went into the file and compare.
    dec, c2 = decode(payload, k1, k2, seed)
    assert dec == src, "self-check failed: decoded source differs"
    assert c2 == chk, "self-check failed: checksum differs"
    print(f"source_bytes={len(src)} payload_chars={len(payload)} chk={chk}")
    print(f"wrote {OUT.relative_to(ROOT)} ({len(text)} chars) and mirrored to {MIRROR.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
