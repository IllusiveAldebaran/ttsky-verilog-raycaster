# This file is public domain, it can be freely copied without restrictions.
# SPDX-License-Identifier: CC0-1.0
# ruff: noqa: F841
# fmt: off
from __future__ import annotations

import os

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import ClockCycles
from cocotb.triggers import RisingEdge, Timer

from dataclasses import dataclass


# fixed precision math, variables, constants, functions
FRACTION_BITS = 8
SCALE = 1 << FRACTION_BITS  # 256
H_DISPLAY = 640
V_DISPLAY = 480
planeZ = 0.5

# uio pin bits, matching dda.sv's UIO_POS_LOAD/UIO_MAP_REQ/UIO_RESULT_VALID
UIO_POS_LOAD     = 1
UIO_MAP_REQ      = 2
UIO_RESULT_VALID = 3

# Gate-level sim (test/Makefile's GATES=yes) compiles the synthesized
# netlist instead of src/dda.sv, so RTL variable names like cameraX_f or
# mapX_init no longer exist as nets. Tests that peek at those internals
# only make sense against RTL - skip them at gate level.
GATES = os.environ.get("GATES", "no") == "yes"

def to_fixed(val: float) -> int:
    return int(val * SCALE)

def from_fixed(val: int) -> float:
    return val / SCALE

# Python equivalent of fix_to_str()/FIX() from bam_table.c.
# `num` must already be a properly signed Python int, e.g. from
# dut.<signal>.value.signed_integer, not a raw unsigned bit pattern.
def fixed_to_str(num: int) -> str:
    a = abs(num)
    sign = "-" if num < 0 else ""
    int_part = a >> FRACTION_BITS
    frac_part = ((a & 0xFF) * 100000) >> FRACTION_BITS
    return f"{sign}{int_part}.{frac_part:05d}"
# end of fixed string math functions, variables, etc.


@dataclass
class gameState:
    MAP_WIDTH: int
    MAP_HEIGHT: int
    player_posX_f: int
    player_posY_f: int
    player_dirX_f: int
    player_dirY_f: int
    worldMap: list[list[int]]
    COLOR_LOOKUP: dict[int, list[int]]

RGB_Black     = [  0,   0,   0];
RGB_Red       = [255,   0,   0];
RGB_Green     = [  0, 255,   0];
RGB_Blue      = [  0,   0, 255];
RGB_Cyan      = [  0, 255, 255];
RGB_Magenta   = [255,   0, 255];
RGB_Yellow    = [255, 255,   0];
RGB_White     = [255, 255, 255];
RGB_Gray      = [128, 128, 128];
RGB_Grey      = [192, 192, 192];
RGB_Maroon    = [128,   0,   0];
RGB_Darkgreen = [  0, 128,   0];
RGB_Navy      = [  0,   0, 128];
RGB_Teal      = [  0, 128, 128];
RGB_Purple    = [128,   0, 128];
RGB_Olive     = [128, 128,   0];


game_state0 = gameState(MAP_WIDTH=24, MAP_HEIGHT=48, 
                        player_posX_f=to_fixed(12), 
                        player_posY_f=to_fixed(12), 
                        player_dirX_f=to_fixed(-1), 
                        player_dirY_f=to_fixed(0), 
                        worldMap = [
                            [8,8,8,8,8,8,8,8,8,8,8,4,4,6,2,4,6,4,6,4,4,4,6,4],
                            [8,0,0,0,0,0,0,0,0,0,8,4,0,0,0,0,0,0,0,0,0,0,0,4],
                            [8,0,3,3,0,0,0,0,0,8,8,4,0,0,0,0,0,0,0,0,0,0,0,6],
                            [8,0,0,3,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,6],
                            [8,0,3,3,0,0,0,0,0,8,8,4,0,0,0,0,0,0,0,0,0,0,0,4],
                            [8,0,0,0,0,0,0,0,0,0,8,4,0,0,0,0,0,6,6,6,0,6,4,6],
                            [8,8,8,8,0,8,8,8,8,8,8,4,4,0,4,4,4,6,0,0,0,0,0,6],
                            [7,7,7,7,0,7,7,7,7,0,8,0,0,0,8,0,8,4,0,4,0,6,0,6],
                            [7,7,0,0,0,0,0,0,7,0,1,2,0,0,0,1,8,6,0,0,0,0,0,6],
                            [7,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,8,6,0,0,0,0,0,4],
                            [7,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,8,6,0,6,0,6,0,6],
                            [7,7,0,0,0,0,0,0,7,0,0,0,0,0,0,8,8,6,4,6,0,6,6,6],
                            [7,7,7,7,0,7,7,7,7,0,0,0,0,0,8,4,8,3,3,3,0,3,3,3],
                            [2,2,2,2,0,2,2,2,2,0,0,0,0,0,6,0,6,3,0,0,0,0,0,3],
                            [2,2,0,0,0,0,0,2,2,0,0,0,0,0,0,0,4,3,0,0,0,0,0,3],
                            [2,0,0,0,0,0,0,0,2,0,0,0,0,0,0,0,4,3,0,0,0,0,0,3],
                            [1,0,0,0,0,0,0,0,1,0,0,0,4,0,6,0,6,3,3,0,0,0,3,3],
                            [2,0,0,0,0,0,0,0,2,2,0,0,2,0,2,6,6,0,0,5,0,5,0,5],
                            [2,2,0,0,0,0,0,2,2,2,0,0,0,0,2,0,5,0,5,0,0,0,5,5],
                            [2,0,0,0,0,0,0,0,2,0,0,0,0,0,2,5,0,5,0,5,0,5,0,5],
                            [1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,5],
                            [2,0,0,0,0,0,0,0,2,0,0,0,0,0,2,5,0,5,0,5,0,5,0,5],
                            [2,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,5],
                            [2,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,5],
                            [8,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,4],
                            [8,0,0,0,0,0,0,0,0,0,8,4,0,0,0,0,0,0,0,0,0,0,0,4],
                            [8,0,3,3,0,0,0,0,0,8,8,4,0,0,0,0,0,0,0,0,0,0,0,6],
                            [8,0,0,3,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,6],
                            [8,0,3,3,0,0,0,0,0,8,8,4,0,0,0,0,0,0,0,0,0,0,0,4],
                            [8,0,0,0,0,0,0,0,0,0,8,4,0,0,0,0,0,6,6,5,0,6,4,5],
                            [8,8,8,8,0,8,8,8,8,8,8,4,4,4,4,0,0,0,0,5,0,0,0,5],
                            [7,7,7,7,0,7,7,7,7,0,8,0,8,0,8,0,0,0,0,5,0,0,0,5],
                            [7,7,0,0,0,0,0,0,7,8,0,8,0,8,0,0,0,0,0,5,0,0,0,5],
                            [7,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,5,0,0,0,5],
                            [7,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,5,0,0,0,5],
                            [7,7,0,0,0,0,0,0,7,8,0,8,0,8,0,0,0,0,0,5,0,0,0,5],
                            [7,7,7,7,0,7,7,7,7,8,8,4,0,6,8,0,0,0,0,5,0,0,0,5],
                            [2,2,2,2,0,2,2,2,2,4,6,4,0,0,6,0,0,0,0,5,0,0,0,5],
                            [2,2,0,0,0,0,0,2,2,4,0,0,0,0,0,0,0,0,0,5,0,0,0,5],
                            [2,0,0,0,0,0,0,0,2,4,0,0,0,0,0,0,0,0,0,5,0,0,0,5],
                            [1,0,0,0,0,0,0,0,1,4,4,4,4,4,6,0,0,0,0,5,0,0,0,5],
                            [2,0,0,0,0,0,0,0,2,2,2,1,2,2,2,0,0,0,0,5,0,0,0,5],
                            [2,2,0,0,0,0,0,2,2,2,0,0,0,2,2,0,0,0,0,5,0,0,0,5],
                            [2,0,0,0,0,0,0,0,2,0,0,0,0,0,2,0,0,0,0,5,0,0,0,5],
                            [1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,5,0,0,0,5],
                            [2,0,0,0,0,0,0,0,2,0,0,0,0,0,2,0,0,0,0,5,0,0,0,5],
                            [2,2,0,0,0,0,0,2,2,2,0,0,0,2,2,0,0,0,0,5,0,0,0,5],
                            [2,2,2,2,1,2,2,2,2,2,2,1,2,2,2,5,5,5,5,5,5,5,5,5] 
                            ],
                        COLOR_LOOKUP = {
                                0 : RGB_Black     ,
                                1 : RGB_Red       ,
                                2 : RGB_Green     ,
                                3 : RGB_Blue      ,
                                4 : RGB_White     ,
                                5 : RGB_Yellow    ,
                                6 : RGB_Yellow    ,
                                7 : RGB_Yellow    ,
                                8 : RGB_Yellow    , # goes up to 8
                                }
)



game_state1 = gameState(MAP_WIDTH=24, MAP_HEIGHT=48, 
                        player_posX_f=to_fixed(12), 
                        player_posY_f=to_fixed(12), 
                        player_dirX_f=to_fixed(-1), 
                        player_dirY_f=to_fixed(0), 
                        worldMap = [
                            [8,8,8,8,8,8,8,8,8,8,8,4,4,6,2,4,6,4,6,4,4,4,6,4],
                            [8,0,0,0,0,0,0,0,0,0,8,4,0,0,0,0,0,0,0,0,0,0,0,4],
                            [8,0,3,3,0,0,0,0,0,8,8,4,0,0,0,0,0,0,0,0,0,0,0,6],
                            [8,0,0,3,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,6],
                            [8,0,3,3,0,0,0,0,0,8,8,4,0,0,0,0,0,0,0,0,0,0,0,4],
                            [8,0,0,0,0,0,0,0,0,0,8,4,0,0,0,0,0,6,6,6,0,6,4,6],
                            [8,8,8,8,0,8,8,8,8,8,8,4,4,0,4,4,4,6,0,0,0,0,0,6],
                            [7,7,7,7,0,7,7,7,7,0,8,0,0,0,8,0,8,4,0,4,0,6,0,6],
                            [7,7,0,0,0,0,0,0,7,0,1,2,0,0,0,1,8,6,0,0,0,0,0,6],
                            [7,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,8,6,0,0,0,0,0,4],
                            [7,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,8,6,0,6,0,6,0,6],
                            [7,7,0,0,0,0,0,0,7,0,0,0,0,0,0,8,8,6,4,6,0,6,6,6],
                            [7,7,7,7,0,7,7,7,7,0,0,0,0,0,8,4,8,3,3,3,0,3,3,3],
                            [2,2,2,2,0,2,2,2,2,0,0,0,0,0,6,0,6,3,0,0,0,0,0,3],
                            [2,2,0,0,0,0,0,2,2,0,0,0,0,0,0,0,4,3,0,0,0,0,0,3],
                            [2,0,0,0,0,0,0,0,2,0,0,0,0,0,0,0,4,3,0,0,0,0,0,3],
                            [1,0,0,0,0,0,0,0,1,0,0,0,4,0,6,0,6,3,3,0,0,0,3,3],
                            [2,0,0,0,0,0,0,0,2,2,0,0,2,0,2,6,6,0,0,5,0,5,0,5],
                            [2,2,0,0,0,0,0,2,2,2,0,0,0,0,2,0,5,0,5,0,0,0,5,5],
                            [2,0,0,0,0,0,0,0,2,0,0,0,0,0,2,5,0,5,0,5,0,5,0,5],
                            [1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,5],
                            [2,0,0,0,0,0,0,0,2,0,0,0,0,0,2,5,0,5,0,5,0,5,0,5],
                            [2,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,5],
                            [2,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,5],
                            [8,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,4],
                            [8,0,0,0,0,0,0,0,0,0,8,4,0,0,0,0,0,0,0,0,0,0,0,4],
                            [8,0,3,3,0,0,0,0,0,8,8,4,0,0,0,0,0,0,0,0,0,0,0,6],
                            [8,0,0,3,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,6],
                            [8,0,3,3,0,0,0,0,0,8,8,4,0,0,0,0,0,0,0,0,0,0,0,4],
                            [8,0,0,0,0,0,0,0,0,0,8,4,0,0,0,0,0,6,6,5,0,6,4,5],
                            [8,8,8,8,0,8,8,8,8,8,8,4,4,4,4,0,0,0,0,5,0,0,0,5],
                            [7,7,7,7,0,7,7,7,7,0,8,0,8,0,8,0,0,0,0,5,0,0,0,5],
                            [7,7,0,0,0,0,0,0,7,8,0,8,0,8,0,0,0,0,0,5,0,0,0,5],
                            [7,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,5,0,0,0,5],
                            [7,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,5,0,0,0,5],
                            [7,7,0,0,0,0,0,0,7,8,0,8,0,8,0,0,0,0,0,5,0,0,0,5],
                            [7,7,7,7,0,7,7,7,7,8,8,4,0,6,8,0,0,0,0,5,0,0,0,5],
                            [2,2,2,2,0,2,2,2,2,4,6,4,0,0,6,0,0,0,0,5,0,0,0,5],
                            [2,2,0,0,0,0,0,2,2,4,0,0,0,0,0,0,0,0,0,5,0,0,0,5],
                            [2,0,0,0,0,0,0,0,2,4,0,0,0,0,0,0,0,0,0,5,0,0,0,5],
                            [1,0,0,0,0,0,0,0,1,4,4,4,4,4,6,0,0,0,0,5,0,0,0,5],
                            [2,0,0,0,0,0,0,0,2,2,2,1,2,2,2,0,0,0,0,5,0,0,0,5],
                            [2,2,0,0,0,0,0,2,2,2,0,0,0,2,2,0,0,0,0,5,0,0,0,5],
                            [2,0,0,0,0,0,0,0,2,0,0,0,0,0,2,0,0,0,0,5,0,0,0,5],
                            [1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,5,0,0,0,5],
                            [2,0,0,0,0,0,0,0,2,0,0,0,0,0,2,0,0,0,0,5,0,0,0,5],
                            [2,2,0,0,0,0,0,2,2,2,0,0,0,2,2,0,0,0,0,5,0,0,0,5],
                            [2,2,2,2,1,2,2,2,2,2,2,1,2,2,2,5,5,5,5,5,5,5,5,5] 
                            ],
                        COLOR_LOOKUP = {
                                0 : RGB_Black     ,
                                1 : RGB_Red       ,
                                2 : RGB_Green     ,
                                3 : RGB_Blue      ,
                                4 : RGB_Cyan      ,
                                5 : RGB_Magenta   ,
                                6 : RGB_Yellow    ,
                                7 : RGB_White     ,
                                8 : RGB_Gray      ,
                                9 : RGB_Grey      ,
                                10 : RGB_Maroon    ,
                                11 : RGB_Darkgreen ,
                                12 : RGB_Navy      ,
                                13 : RGB_Teal      ,
                                14 : RGB_Purple    ,
                                15 : RGB_Olive     ,
                                }
)
#print(game_state0.worldMap)  # Output: Point(x=15, y=20, label='origin')


#
# BEGIN TESTS
#


# test_hello_world
@cocotb.test
async def test_hello_world(dut):
    cocotb.log.info("Hello, World!")
# end test_hello_world

# test_accessing
@cocotb.test
async def test_accessing(dut):
    # Gets a reference to the 'clk' object
    handle_to_clk = dut.clk
# end test_accessing

# test_edge_trigger
async def reset(dut):
    # Set initial values for the signals.
    dut.ena.value = 1
    dut.rst_n.value = 1
    #dut.set.value = 0
    #dut.din.value = 0

    # Keep the reset signal asserted (low) for 3 clock cycles.
    dut.rst_n.value = 0
    for _ in range(3):
        await RisingEdge(dut.clk)
    dut.rst_n.value = 1

# test_cameraX, column 0
# The values tested here are gotten from a specific world placement, direction, frame and column
# They're hard coded
@cocotb.test(skip=GATES)
async def test_cameraX(dut):
    Clock(dut.clk, 10, "ns").start()
    await reset(dut)

    # x:1, screenWidth:640, matching the C call cameraX = fixed_mul(2*FRACTION_DIVISOR,
    # fixed_div(INT2FIXED(x), INT2FIXED(screenWidth))) - FRACTION_DIVISOR;
    await Timer(1, "ns")

    cameraX = dut.user_project.cameraX_f.value.to_signed()

    # same two prints as the C code:
    #   printf("CameraX: %x\n", cameraX);
    #   printf("CameraX: %s\n", FIX(cameraX));
    cocotb.log.info(f"CameraX: {cameraX & 0xFFFF:x}")
    cocotb.log.info(f"CameraX: {fixed_to_str(cameraX)}")

    assert cameraX == -256
    assert f"{cameraX & 0xFFFF:x}" == "ff00"
    #assert fixed_to_str(cameraX) == "-0.99688"
# end test_cameraX

# test map coords, column 0
# The values tested here are gotten from a specific world placement, direction, frame and column
# They're hard coded
@cocotb.test(skip=GATES)
async def test_mapCoords(dut):
    Clock(dut.clk, 10, "ns").start()
    await reset(dut)

    # Send position info to dut
    # pos_load: 9-cycle burst. First cycle is just dda.sv noticing the
    # strobe - no byte is captured on it - then 8 bytes stream in:
    # posX_f[15:8..0], posY_f[15:8..0], dirX_f[15:8..0], dirY_f[15:8..0].
    posX_f = game_state0.player_posX_f
    posY_f = game_state0.player_posY_f
    dirX_f = game_state0.player_dirX_f
    dirY_f = game_state0.player_dirY_f
    dut.uio_in.value = 1 << UIO_POS_LOAD
    await RisingEdge(dut.clk)
    await Timer(1, "ns")
    dut.ui_in.value = (posX_f >> 8) & 0xFF
    await RisingEdge(dut.clk)
    await Timer(1, "ns")
    dut.ui_in.value = posX_f & 0xFF
    await RisingEdge(dut.clk)
    await Timer(1, "ns")
    dut.ui_in.value = (posY_f >> 8) & 0xFF
    await RisingEdge(dut.clk)
    await Timer(1, "ns")
    dut.ui_in.value = posY_f & 0xFF
    await RisingEdge(dut.clk)
    await Timer(1, "ns")
    dut.ui_in.value = (dirX_f >> 8) & 0xFF
    await RisingEdge(dut.clk)
    await Timer(1, "ns")
    dut.ui_in.value = dirX_f & 0xFF
    await RisingEdge(dut.clk)
    await Timer(1, "ns")
    dut.ui_in.value = (dirY_f >> 8) & 0xFF
    await RisingEdge(dut.clk)
    await Timer(1, "ns")
    dut.ui_in.value = dirY_f & 0xFF
    await RisingEdge(dut.clk)
    await Timer(1, "ns")
    dut.uio_in.value = 0
    dut.ui_in.value = 0

    # col is a free-running counter now - no col_req to send. mapX_init is
    # purely combinational off posX_f anyway, so it's already correct the
    # instant pos_load finishes, regardless of which column col is on.
    mapX = dut.user_project.mapX_init.value.to_signed()

    cocotb.log.info(f"Starting from mapX: {mapX}")
    assert f"{mapX}" == "12"

@cocotb.test(skip=GATES)
async def test_rayDirXY(dut):
    Clock(dut.clk, 10, "ns").start()
    await reset(dut)

    # Send position info to dut
    # pos_load: 9-cycle burst. First cycle is just dda.sv noticing the
    # strobe - no byte is captured on it - then 8 bytes stream in:
    # posX_f[15:8..0], posY_f[15:8..0], dirX_f[15:8..0], dirY_f[15:8..0].
    posX_f = game_state0.player_posX_f
    posY_f = game_state0.player_posY_f
    dirX_f = game_state0.player_dirX_f
    dirY_f = game_state0.player_dirY_f
    dut.uio_in.value = 1 << UIO_POS_LOAD
    await RisingEdge(dut.clk)
    await Timer(1, "ns")
    dut.ui_in.value = (posX_f >> 8) & 0xFF
    await RisingEdge(dut.clk)
    await Timer(1, "ns")
    dut.ui_in.value = posX_f & 0xFF
    await RisingEdge(dut.clk)
    await Timer(1, "ns")
    dut.ui_in.value = (posY_f >> 8) & 0xFF
    await RisingEdge(dut.clk)
    await Timer(1, "ns")
    dut.ui_in.value = posY_f & 0xFF
    await RisingEdge(dut.clk)
    await Timer(1, "ns")
    dut.ui_in.value = (dirX_f >> 8) & 0xFF
    await RisingEdge(dut.clk)
    await Timer(1, "ns")
    dut.ui_in.value = dirX_f & 0xFF
    await RisingEdge(dut.clk)
    await Timer(1, "ns")
    dut.ui_in.value = (dirY_f >> 8) & 0xFF
    await RisingEdge(dut.clk)
    await Timer(1, "ns")
    dut.ui_in.value = dirY_f & 0xFF
    await RisingEdge(dut.clk)
    await Timer(1, "ns")
    dut.uio_in.value = 0
    dut.ui_in.value = 0

    # rayDirX_f/rayDirY_f are registers now, latched in RAYDIR_X and DIV_X
    await RisingEdge(dut.clk)
    await RisingEdge(dut.clk)
    await RisingEdge(dut.clk)
    await Timer(1, "ns")

    rayDirX = dut.user_project.rayDirX_f.value.to_signed()
    rayDirY = dut.user_project.rayDirY_f.value.to_signed()

    # same two prints as the C code:
    #   printf("CameraX: %x\n", rayDirX);
    #   printf("CameraX: %s\n", FIX(rayDirX));
    cocotb.log.info(f"rayDirX: {rayDirX & 0xFFFF:x}")
    cocotb.log.info(f"rayDirX: {fixed_to_str(rayDirX)}")
    cocotb.log.info(f"rayDirY: {rayDirY & 0xFFFF:x}")
    cocotb.log.info(f"rayDirY: {fixed_to_str(rayDirY)}")

    assert f"{rayDirX & 0xFFFF:x}" == "ff00"
    assert fixed_to_str(rayDirX) == "-1.00000"

    # This is from col 1: "ffff55dd"
    # This one is for col 0:
    assert f"{rayDirY & 0xFFFF:x}" == "ff56"
    assert fixed_to_str(rayDirY) == "-0.66406"
# end test_rayDir

# test delta Dist init values, column 0
# The values tested here are gotten from a specific world placement, direction, frame and column
# They're hard coded
@cocotb.test(skip=GATES)
async def test_deltaDist(dut):
    Clock(dut.clk, 10, "ns").start()
    await reset(dut)

    # Send position info to dut
    # pos_load: 9-cycle burst. First cycle is just dda.sv noticing the
    # strobe - no byte is captured on it - then 8 bytes stream in:
    # posX_f[15:8..0], posY_f[15:8..0], dirX_f[15:8..0], dirY_f[15:8..0].
    posX_f = game_state0.player_posX_f
    posY_f = game_state0.player_posY_f
    dirX_f = game_state0.player_dirX_f
    dirY_f = game_state0.player_dirY_f
    dut.uio_in.value = 1 << UIO_POS_LOAD
    await RisingEdge(dut.clk)
    await Timer(1, "ns")
    dut.ui_in.value = (posX_f >> 8) & 0xFF
    await RisingEdge(dut.clk)
    await Timer(1, "ns")
    dut.ui_in.value = posX_f & 0xFF
    await RisingEdge(dut.clk)
    await Timer(1, "ns")
    dut.ui_in.value = (posY_f >> 8) & 0xFF
    await RisingEdge(dut.clk)
    await Timer(1, "ns")
    dut.ui_in.value = posY_f & 0xFF
    await RisingEdge(dut.clk)
    await Timer(1, "ns")
    dut.ui_in.value = (dirX_f >> 8) & 0xFF
    await RisingEdge(dut.clk)
    await Timer(1, "ns")
    dut.ui_in.value = dirX_f & 0xFF
    await RisingEdge(dut.clk)
    await Timer(1, "ns")
    dut.ui_in.value = (dirY_f >> 8) & 0xFF
    await RisingEdge(dut.clk)
    await Timer(1, "ns")
    dut.ui_in.value = dirY_f & 0xFF
    await RisingEdge(dut.clk)
    await Timer(1, "ns")
    dut.uio_in.value = 0
    dut.ui_in.value = 0

    # deltaDistX_f/deltaDistY_f are no longer combinational - dda.sv now
    # runs two back-to-back sequential divisions (seq_div, one quotient
    # bit per cycle) before they're valid. Give it generous margin to
    # finish both before sampling.
    for _ in range(80):
        await RisingEdge(dut.clk)
    await Timer(1, "ns")

    deltaDistX = dut.user_project.deltaDistX_f.value.to_signed()
    deltaDistY = dut.user_project.deltaDistY_f.value.to_signed()

    # correct values in c code for column 0
    # deltaDistX: 100 aka 1.00000
    # deltaDistY: 181 aka 1.50390
    cocotb.log.info(f"deltaDistX: {deltaDistX & 0xFFFF:x}")
    cocotb.log.info(f"deltaDistX: {fixed_to_str(deltaDistX)}")
    cocotb.log.info(f"deltaDistY: {deltaDistY & 0xFFFF:x}")
    cocotb.log.info(f"deltaDistY: {fixed_to_str(deltaDistY)}")

    assert f"{deltaDistX & 0xFFFF:x}" == "100"
    assert fixed_to_str(deltaDistX) == "1.00000"
    assert f"{deltaDistY & 0xFFFF:x}" == "181"
    assert fixed_to_str(deltaDistY) == "1.50390"


# sideDist should fly this way
# used in this test and the following
# includes init and exit conidition aka hit = 1
#sideDist: (       0,        0), or (0.00000, 0.00000)
#sideDist: (       0,    18132), or (0.00000, 1.50466)
#sideDist: (   10000,    18132), or (1.00000, 1.50466)
#sideDist: (   20000,    18132), or (2.00000, 1.50466)
#sideDist: (   20000,    30264), or (2.00000, 3.00933)
#sideDist: (   30000,    30264), or (3.00000, 3.00933)
#sideDist: (   40000,    30264), or (4.00000, 3.00933)
# test side Dist init values, column 1**** however for some reason I guess column0 passes and I'm not touching it
# The values tested here are gotten from a specific world placement, direction, frame and column
# They're hard coded
@cocotb.test(skip=GATES)
async def test_sideDistInit(dut):
    # test the init of column 0
    Clock(dut.clk, 10, "ns").start()
    await reset(dut)

    # Send position info to dut
    # pos_load: 9-cycle burst. First cycle is just dda.sv noticing the
    # strobe - no byte is captured on it - then 8 bytes stream in:
    # posX_f[15:8..0], posY_f[15:8..0], dirX_f[15:8..0], dirY_f[15:8..0].
    posX_f = game_state0.player_posX_f
    posY_f = game_state0.player_posY_f
    dirX_f = game_state0.player_dirX_f
    dirY_f = game_state0.player_dirY_f
    dut.uio_in.value = 1 << UIO_POS_LOAD
    await RisingEdge(dut.clk)
    await Timer(1, "ns")
    dut.ui_in.value = (posX_f >> 8) & 0xFF
    await RisingEdge(dut.clk)
    await Timer(1, "ns")
    dut.ui_in.value = posX_f & 0xFF
    await RisingEdge(dut.clk)
    await Timer(1, "ns")
    dut.ui_in.value = (posY_f >> 8) & 0xFF
    await RisingEdge(dut.clk)
    await Timer(1, "ns")
    dut.ui_in.value = posY_f & 0xFF
    await RisingEdge(dut.clk)
    await Timer(1, "ns")
    dut.ui_in.value = (dirX_f >> 8) & 0xFF
    await RisingEdge(dut.clk)
    await Timer(1, "ns")
    dut.ui_in.value = dirX_f & 0xFF
    await RisingEdge(dut.clk)
    await Timer(1, "ns")
    dut.ui_in.value = (dirY_f >> 8) & 0xFF
    await RisingEdge(dut.clk)
    await Timer(1, "ns")
    dut.ui_in.value = dirY_f & 0xFF
    await RisingEdge(dut.clk)
    await Timer(1, "ns")
    dut.uio_in.value = 0
    dut.ui_in.value = 0

    sideDistX = dut.user_project.sideDistX_f.value.to_signed()
    sideDistY = dut.user_project.sideDistY_f.value.to_signed()


    # correct values in c code
    cocotb.log.info(f"sideDistX: {sideDistX & 0xFFFF:x}")
    cocotb.log.info(f"sideDistX: {fixed_to_str(sideDistX)}")
    cocotb.log.info(f"sideDistY: {sideDistY & 0xFFFF:x}")
    cocotb.log.info(f"sideDistY: {fixed_to_str(sideDistY)}")

    assert f"{sideDistX & 0xFFFF:x}" == "0"
    assert fixed_to_str(sideDistX) == "0.00000"
    assert f"{sideDistY & 0xFFFF:x}" == "0"
    assert fixed_to_str(sideDistY) == "0.00000"

@cocotb.test
async def test_sideDistDDAHit(dut):
    # test the dda to hit of column 1
    # Checks if it hit the wall I expect it to, in the world it should, and
    # that the result actually comes back over the result_valid burst.
    # worldMap now lives off-chip, so the FPGA side of the protocol - the
    # pos_load burst, answering map_req, collecting result_valid - is all
    # played by hand below instead of poking dut.col/dut.posX_f directly.
    Clock(dut.clk, 10, "ns").start()
    await reset(dut)

    # pos_load: 9-cycle burst. First cycle is just dda.sv noticing the
    # strobe - no byte is captured on it - then 8 bytes stream in:
    # posX_f[15:8..0], posY_f[15:8..0], dirX_f[15:8..0], dirY_f[15:8..0].
    posX_f = game_state0.player_posX_f
    posY_f = game_state0.player_posY_f
    dirX_f = game_state0.player_dirX_f
    dirY_f = game_state0.player_dirY_f
    dut.uio_in.value = 1 << UIO_POS_LOAD
    await RisingEdge(dut.clk)
    await Timer(1, "ns")
    dut.ui_in.value = (posX_f >> 8) & 0xFF
    await RisingEdge(dut.clk)
    await Timer(1, "ns")
    dut.ui_in.value = posX_f & 0xFF
    await RisingEdge(dut.clk)
    await Timer(1, "ns")
    dut.ui_in.value = (posY_f >> 8) & 0xFF
    await RisingEdge(dut.clk)
    await Timer(1, "ns")
    dut.ui_in.value = posY_f & 0xFF
    await RisingEdge(dut.clk)
    await Timer(1, "ns")
    dut.ui_in.value = (dirX_f >> 8) & 0xFF
    await RisingEdge(dut.clk)
    await Timer(1, "ns")
    dut.ui_in.value = dirX_f & 0xFF
    await RisingEdge(dut.clk)
    await Timer(1, "ns")
    dut.ui_in.value = (dirY_f >> 8) & 0xFF
    await RisingEdge(dut.clk)
    await Timer(1, "ns")
    dut.ui_in.value = dirY_f & 0xFF
    await RisingEdge(dut.clk)
    await Timer(1, "ns")
    dut.uio_in.value = 0
    dut.ui_in.value = 0

    # col is a free-running counter now - no col_req to send. The ray that
    # starts right after pos_load is whichever column col happens to be on.

    # Service however many map_req rounds the walk needs - mapX then mapY
    # on uo_out while map_req is high, worldMap[mapX][mapY] placed on
    # ui_in the cycle after it drops - then collect the 5-byte
    # result_valid burst. Bounded so a stuck FSM fails loudly.
    result_bytes = []
    map_x = None
    for _ in range(500):
        await RisingEdge(dut.clk)
        await Timer(1, "ns")
        uio_out = int(dut.uio_out.value)

        if (uio_out >> UIO_MAP_REQ) & 1:
            if map_x is None:
                map_x = int(dut.uo_out.value)  # this cycle carries mapX
            else:
                map_y = int(dut.uo_out.value)  # this cycle carries mapY
                dut.ui_in.value = game_state0.worldMap[map_x][map_y]
                map_x = None
        elif (uio_out >> UIO_RESULT_VALID) & 1:
            result_bytes.append(int(dut.uo_out.value))
            if len(result_bytes) == 3:
                break
    else:
        assert False, "timed out waiting for result_valid burst"

    wall_hit = (result_bytes[0] >> 1) & 0xF
    side = result_bytes[0] & 1
    perpWallDist = (result_bytes[1] << 8) | result_bytes[2]

    cocotb.log.info(f"wall_hit: {wall_hit}")
    cocotb.log.info(f"side: {side}")
    cocotb.log.info(f"perpWallDist: {perpWallDist & 0xFFFF:x}")
    cocotb.log.info(f"perpWallDist: {fixed_to_str(perpWallDist)}")

    # independently computed for col=1, pos=(12,12): mapX=8 mapY=10,
    # worldMap[8][10]=1 (red), side=0, perpWallDist=3.00000
    assert wall_hit == 1
    assert side == 0
    assert f"{perpWallDist & 0xFFFF:x}" == "300"
    assert fixed_to_str(perpWallDist) == "3.00000"


# Draw out column 0
@cocotb.test
async def test_frame_column0(dut):
    # test the dda to hit of column 1
    # Checks if it hit the wall I expect it to, in the world it should, and
    # that the result actually comes back over the result_valid burst.
    # worldMap now lives off-chip, so the FPGA side of the protocol - the
    # pos_load burst, answering map_req, collecting result_valid - is all
    # played by hand below instead of poking dut.col/dut.posX_f directly.
    Clock(dut.clk, 10, "ns").start()
    await reset(dut)

    # pos_load: 9-cycle burst. First cycle is just dda.sv noticing the
    # strobe - no byte is captured on it - then 8 bytes stream in:
    # posX_f[15:8..0], posY_f[15:8..0], dirX_f[15:8..0], dirY_f[15:8..0].
    posX_f = game_state0.player_posX_f
    posY_f = game_state0.player_posY_f
    dirX_f = game_state0.player_dirX_f
    dirY_f = game_state0.player_dirY_f
    dut.uio_in.value = 1 << UIO_POS_LOAD
    await RisingEdge(dut.clk)
    await Timer(1, "ns")
    dut.ui_in.value = (posX_f >> 8) & 0xFF
    await RisingEdge(dut.clk)
    await Timer(1, "ns")
    dut.ui_in.value = posX_f & 0xFF
    await RisingEdge(dut.clk)
    await Timer(1, "ns")
    dut.ui_in.value = (posY_f >> 8) & 0xFF
    await RisingEdge(dut.clk)
    await Timer(1, "ns")
    dut.ui_in.value = posY_f & 0xFF
    await RisingEdge(dut.clk)
    await Timer(1, "ns")
    dut.ui_in.value = (dirX_f >> 8) & 0xFF
    await RisingEdge(dut.clk)
    await Timer(1, "ns")
    dut.ui_in.value = dirX_f & 0xFF
    await RisingEdge(dut.clk)
    await Timer(1, "ns")
    dut.ui_in.value = (dirY_f >> 8) & 0xFF
    await RisingEdge(dut.clk)
    await Timer(1, "ns")
    dut.ui_in.value = dirY_f & 0xFF
    await RisingEdge(dut.clk)
    await Timer(1, "ns")
    dut.uio_in.value = 0
    dut.ui_in.value = 0

    # col is a free-running counter now - no col_req to send. The ray that
    # starts right after pos_load is whichever column col happens to be on.

    # Service however many map_req rounds the walk needs - mapX then mapY
    # on uo_out while map_req is high, worldMap[mapX][mapY] placed on
    # ui_in the cycle after it drops - then collect the 5-byte
    # result_valid burst. Bounded so a stuck FSM fails loudly.
    result_bytes = []
    map_x = None
    last_ray_head = 0
    for _ in range(500):
        await RisingEdge(dut.clk)
        await Timer(1, "ns")
        uio_out = int(dut.uio_out.value)

        if (uio_out >> UIO_MAP_REQ) & 1:
            if map_x is None:
                map_x = int(dut.uo_out.value)  # this cycle carries mapX
            else:
                map_y = int(dut.uo_out.value)  # this cycle carries mapY
                dut.ui_in.value = game_state0.worldMap[map_x][map_y]
                last_ray_head = game_state0.worldMap[map_x][map_y]
                map_x = None
        elif (uio_out >> UIO_RESULT_VALID) & 1:
            result_bytes.append(int(dut.uo_out.value))
            if len(result_bytes) == 3:
                break
    else:
        assert False, "timed out waiting for result_valid burst"

    wall_hit = (result_bytes[0] >> 1) & 0xF
    side = result_bytes[0] & 1
    perpWallDist = (result_bytes[1] << 8) | result_bytes[2]

    # all-black framebuffer; we only fill in what write_en actually gives us
    framebuffer = [[0, 0, 0] for _ in range(H_DISPLAY * V_DISPLAY)]

    columns_to_render = 1  # a couple columns is enough to spot a wiring bug
    cycle_budget = columns_to_render * V_DISPLAY

    lineHeight = V_DISPLAY / from_fixed(perpWallDist)
    drawStart = (planeZ - 1)* lineHeight + V_DISPLAY/2
    if (drawStart < 0):
        drawStart = 0
    drawEnd = planeZ * lineHeight + V_DISPLAY/2
    if(drawEnd >= V_DISPLAY):
        drawEnd = V_DISPLAY - 1

    for vertInd in range(V_DISPLAY):
        if(drawStart < vertInd and vertInd < drawEnd):
            framebuffer[vertInd * H_DISPLAY + 0] = game_state0.COLOR_LOOKUP[last_ray_head] # should hold the last wall hit
            if(side == 1):
                framebuffer[vertInd * H_DISPLAY + 0] = [(x >> 2) for x in framebuffer[vertInd * H_DISPLAY + 0]]
        else:
            framebuffer[vertInd * H_DISPLAY + 0] = game_state0.COLOR_LOOKUP[0] # draw a black screen elsewise


    with open("frame_test.ppm", "w") as f:
        f.write(f"P3\n{H_DISPLAY} {V_DISPLAY}\n255\n")
        for pixel in framebuffer:
            f.write(f"{pixel[0]} {pixel[1]} {pixel[2]}\n")

    cocotb.log.info("wrote hdl/frame_test.ppm")

# Draw out column 0
@cocotb.test
async def test_generate_full_frame_0(dut):
    # all-black framebuffer; we only fill in what write_en actually gives us
    framebuffer = [[0, 0, 0] for _ in range(H_DISPLAY * V_DISPLAY)]

    columns_to_render = 1  # a couple columns is enough to spot a wiring bug
    cycle_budget = columns_to_render * V_DISPLAY
    
    Clock(dut.clk, 10, "ns").start()
    await reset(dut)


    for col in range(H_DISPLAY):
        # pos_load: 9-cycle burst. First cycle is just dda.sv noticing the
        # strobe - no byte is captured on it - then 8 bytes stream in:
        # posX_f[15:8..0], posY_f[15:8..0], dirX_f[15:8..0], dirY_f[15:8..0].
        posX_f = game_state0.player_posX_f
        posY_f = game_state0.player_posY_f
        dirX_f = game_state0.player_dirX_f
        dirY_f = game_state0.player_dirY_f
        dut.uio_in.value = 1 << UIO_POS_LOAD
        await RisingEdge(dut.clk)
        await Timer(1, "ns")
        dut.ui_in.value = (posX_f >> 8) & 0xFF
        await RisingEdge(dut.clk)
        await Timer(1, "ns")
        dut.ui_in.value = posX_f & 0xFF
        await RisingEdge(dut.clk)
        await Timer(1, "ns")
        dut.ui_in.value = (posY_f >> 8) & 0xFF
        await RisingEdge(dut.clk)
        await Timer(1, "ns")
        dut.ui_in.value = posY_f & 0xFF
        await RisingEdge(dut.clk)
        await Timer(1, "ns")
        dut.ui_in.value = (dirX_f >> 8) & 0xFF
        await RisingEdge(dut.clk)
        await Timer(1, "ns")
        dut.ui_in.value = dirX_f & 0xFF
        await RisingEdge(dut.clk)
        await Timer(1, "ns")
        dut.ui_in.value = (dirY_f >> 8) & 0xFF
        await RisingEdge(dut.clk)
        await Timer(1, "ns")
        dut.ui_in.value = dirY_f & 0xFF
        await RisingEdge(dut.clk)
        await Timer(1, "ns")
        dut.uio_in.value = 0
        dut.ui_in.value = 0

        # Service however many map_req rounds the walk needs - mapX then mapY
        # on uo_out while map_req is high, worldMap[mapX][mapY] placed on
        # ui_in the cycle after it drops - then collect the 5-byte
        # result_valid burst. Bounded so a stuck FSM fails loudly.
        result_bytes = []
        map_x = None
        last_ray_head = 0
        for _ in range(500):
            await RisingEdge(dut.clk)
            await Timer(1, "ns")
            uio_out = int(dut.uio_out.value)

            if (uio_out >> UIO_MAP_REQ) & 1:
                if map_x is None:
                    map_x = int(dut.uo_out.value)  # this cycle carries mapX
                else:
                    map_y = int(dut.uo_out.value)  # this cycle carries mapY
                    dut.ui_in.value = game_state0.worldMap[map_x][map_y]
                    last_ray_head = game_state0.worldMap[map_x][map_y]
                    map_x = None
            elif (uio_out >> UIO_RESULT_VALID) & 1:
                result_bytes.append(int(dut.uo_out.value))
                if len(result_bytes) == 3:
                    break
        else:
            assert False, "timed out waiting for result_valid burst"

        wall_hit = (result_bytes[0] >> 1) & 0xF
        side = result_bytes[0] & 1
        perpWallDist = (result_bytes[1] << 8) | result_bytes[2]

        await RisingEdge(dut.clk)
        await Timer(1, "ns")

        lineHeight = V_DISPLAY / from_fixed(perpWallDist)
        drawStart = (planeZ - 1)* lineHeight + V_DISPLAY/2
        if (drawStart < 0):
            drawStart = 0
        drawEnd = planeZ * lineHeight + V_DISPLAY/2
        if(drawEnd >= V_DISPLAY):
            drawEnd = V_DISPLAY - 1

        for vertInd in range(V_DISPLAY):
            if(drawStart < vertInd and vertInd < drawEnd):
                framebuffer[vertInd * H_DISPLAY + col] = game_state0.COLOR_LOOKUP[last_ray_head] # should hold the last wall hit
                if(side == 1):
                    # too dark, doesn't match image, commented out. Still like it though.
                    #framebuffer[vertInd * H_DISPLAY + col] = [(x >> 2) for x in framebuffer[vertInd * H_DISPLAY + col]]
                    framebuffer[vertInd * H_DISPLAY + col] = [(x & 0x0555) for x in framebuffer[vertInd * H_DISPLAY + col]]
            else:
                framebuffer[vertInd * H_DISPLAY + col] = game_state0.COLOR_LOOKUP[0] # draw a black screen elsewise


    filename="full_frame_0"
    with open(filename+".ppm", "w") as f:
        f.write(f"P3\n{H_DISPLAY} {V_DISPLAY}\n255\n")
        for pixel in framebuffer:
            f.write(f"{pixel[0]} {pixel[1]} {pixel[2]}\n")

    cocotb.log.info("wrote hdl/"+filename+".ppm")


@cocotb.test
async def test_generate_full_frame_1(dut):
    # all-black framebuffer; we only fill in what write_en actually gives us
    framebuffer = [[0, 0, 0] for _ in range(H_DISPLAY * V_DISPLAY)]

    columns_to_render = 1  # a couple columns is enough to spot a wiring bug
    cycle_budget = columns_to_render * V_DISPLAY
    
    Clock(dut.clk, 10, "ns").start()
    await reset(dut)


    for col in range(H_DISPLAY):
        # pos_load: 9-cycle burst. First cycle is just dda.sv noticing the
        # strobe - no byte is captured on it - then 8 bytes stream in:
        # posX_f[15:8..0], posY_f[15:8..0], dirX_f[15:8..0], dirY_f[15:8..0].
        posX_f, posY_f, dirX_f, dirY_f = 0x080a, 0x0e47, 0x00d3, 0xff6e
        #posX_f, posY_f, dirX_f, dirY_f = 0x1c57, 0x0102, 0xff31, 0x0099

        dut.uio_in.value = 1 << UIO_POS_LOAD
        await RisingEdge(dut.clk)
        await Timer(1, "ns")
        dut.ui_in.value = (posX_f >> 8) & 0xFF
        await RisingEdge(dut.clk)
        await Timer(1, "ns")
        dut.ui_in.value = posX_f & 0xFF
        await RisingEdge(dut.clk)
        await Timer(1, "ns")
        dut.ui_in.value = (posY_f >> 8) & 0xFF
        await RisingEdge(dut.clk)
        await Timer(1, "ns")
        dut.ui_in.value = posY_f & 0xFF
        await RisingEdge(dut.clk)
        await Timer(1, "ns")
        dut.ui_in.value = (dirX_f >> 8) & 0xFF
        await RisingEdge(dut.clk)
        await Timer(1, "ns")
        dut.ui_in.value = dirX_f & 0xFF
        await RisingEdge(dut.clk)
        await Timer(1, "ns")
        dut.ui_in.value = (dirY_f >> 8) & 0xFF
        await RisingEdge(dut.clk)
        await Timer(1, "ns")
        dut.ui_in.value = dirY_f & 0xFF
        await RisingEdge(dut.clk)
        await Timer(1, "ns")
        dut.uio_in.value = 0
        dut.ui_in.value = 0

        # Service however many map_req rounds the walk needs - mapX then mapY
        # on uo_out while map_req is high, worldMap[mapX][mapY] placed on
        # ui_in the cycle after it drops - then collect the 5-byte
        # result_valid burst. Bounded so a stuck FSM fails loudly.
        result_bytes = []
        map_x = None
        last_ray_head = 0
        for _ in range(500):
            await RisingEdge(dut.clk)
            await Timer(1, "ns")
            uio_out = int(dut.uio_out.value)

            if (uio_out >> UIO_MAP_REQ) & 1:
                if map_x is None:
                    map_x = int(dut.uo_out.value)  # this cycle carries mapX
                else:
                    map_y = int(dut.uo_out.value)  # this cycle carries mapY
                    dut.ui_in.value = game_state0.worldMap[map_x][map_y]
                    last_ray_head = game_state0.worldMap[map_x][map_y]
                    map_x = None
            elif (uio_out >> UIO_RESULT_VALID) & 1:
                result_bytes.append(int(dut.uo_out.value))
                if len(result_bytes) == 3:
                    break
        else:
            assert False, "timed out waiting for result_valid burst"

        wall_hit = (result_bytes[0] >> 1) & 0xF
        side = result_bytes[0] & 1
        perpWallDist = (result_bytes[1] << 8) | result_bytes[2]

        await RisingEdge(dut.clk)
        await Timer(1, "ns")

        lineHeight = V_DISPLAY / from_fixed(perpWallDist)
        drawStart = (planeZ - 1)* lineHeight + V_DISPLAY/2
        if (drawStart < 0):
            drawStart = 0
        drawEnd = planeZ * lineHeight + V_DISPLAY/2
        if(drawEnd >= V_DISPLAY):
            drawEnd = V_DISPLAY - 1

        for vertInd in range(V_DISPLAY):
            if(drawStart < vertInd and vertInd < drawEnd):
                framebuffer[vertInd * H_DISPLAY + col] = game_state0.COLOR_LOOKUP[last_ray_head] # should hold the last wall hit
                if(side == 1):
                    # too dark, doesn't match image, commented out. Still like it though.
                    #framebuffer[vertInd * H_DISPLAY + col] = [(x >> 2) for x in framebuffer[vertInd * H_DISPLAY + col]]
                    framebuffer[vertInd * H_DISPLAY + col] = [(x & 0x0555) for x in framebuffer[vertInd * H_DISPLAY + col]]
            else:
                framebuffer[vertInd * H_DISPLAY + col] = game_state0.COLOR_LOOKUP[0] # draw a black screen elsewise


    filename="full_frame_1"
    with open(filename+".ppm", "w") as f:
        f.write(f"P3\n{H_DISPLAY} {V_DISPLAY}\n255\n")
        for pixel in framebuffer:
            f.write(f"{pixel[0]} {pixel[1]} {pixel[2]}\n")

    cocotb.log.info("wrote hdl/"+filename+".ppm")



@cocotb.test
async def test_generate_full_frame_2(dut):
    # all-black framebuffer; we only fill in what write_en actually gives us
    framebuffer = [[0, 0, 0] for _ in range(H_DISPLAY * V_DISPLAY)]

    columns_to_render = 1  # a couple columns is enough to spot a wiring bug
    cycle_budget = columns_to_render * V_DISPLAY
    
    Clock(dut.clk, 10, "ns").start()
    await reset(dut)


    for col in range(H_DISPLAY):
        # pos_load: 9-cycle burst. First cycle is just dda.sv noticing the
        # strobe - no byte is captured on it - then 8 bytes stream in:
        # posX_f[15:8..0], posY_f[15:8..0], dirX_f[15:8..0], dirY_f[15:8..0].
        posX_f, posY_f, dirX_f, dirY_f = 0x1c57, 0x0102, 0xff31, 0x0099
        #posX_f, posY_f, dirX_f, dirY_f = 0x190c, 0x03c1, 0xff81, 0x00df

        dut.uio_in.value = 1 << UIO_POS_LOAD
        await RisingEdge(dut.clk)
        await Timer(1, "ns")
        dut.ui_in.value = (posX_f >> 8) & 0xFF
        await RisingEdge(dut.clk)
        await Timer(1, "ns")
        dut.ui_in.value = posX_f & 0xFF
        await RisingEdge(dut.clk)
        await Timer(1, "ns")
        dut.ui_in.value = (posY_f >> 8) & 0xFF
        await RisingEdge(dut.clk)
        await Timer(1, "ns")
        dut.ui_in.value = posY_f & 0xFF
        await RisingEdge(dut.clk)
        await Timer(1, "ns")
        dut.ui_in.value = (dirX_f >> 8) & 0xFF
        await RisingEdge(dut.clk)
        await Timer(1, "ns")
        dut.ui_in.value = dirX_f & 0xFF
        await RisingEdge(dut.clk)
        await Timer(1, "ns")
        dut.ui_in.value = (dirY_f >> 8) & 0xFF
        await RisingEdge(dut.clk)
        await Timer(1, "ns")
        dut.ui_in.value = dirY_f & 0xFF
        await RisingEdge(dut.clk)
        await Timer(1, "ns")
        dut.uio_in.value = 0
        dut.ui_in.value = 0

        # Service however many map_req rounds the walk needs - mapX then mapY
        # on uo_out while map_req is high, worldMap[mapX][mapY] placed on
        # ui_in the cycle after it drops - then collect the 5-byte
        # result_valid burst. Bounded so a stuck FSM fails loudly.
        result_bytes = []
        map_x = None
        last_ray_head = 0
        for _ in range(500):
            await RisingEdge(dut.clk)
            await Timer(1, "ns")
            uio_out = int(dut.uio_out.value)

            if (uio_out >> UIO_MAP_REQ) & 1:
                if map_x is None:
                    map_x = int(dut.uo_out.value)  # this cycle carries mapX
                else:
                    map_y = int(dut.uo_out.value)  # this cycle carries mapY
                    dut.ui_in.value = game_state0.worldMap[map_x][map_y]
                    last_ray_head = game_state0.worldMap[map_x][map_y]
                    map_x = None
            elif (uio_out >> UIO_RESULT_VALID) & 1:
                result_bytes.append(int(dut.uo_out.value))
                if len(result_bytes) == 3:
                    break
        else:
            assert False, "timed out waiting for result_valid burst"

        wall_hit = (result_bytes[0] >> 1) & 0xF
        side = result_bytes[0] & 1
        perpWallDist = (result_bytes[1] << 8) | result_bytes[2]

        await RisingEdge(dut.clk)
        await Timer(1, "ns")

        lineHeight = V_DISPLAY / from_fixed(perpWallDist)
        drawStart = (planeZ - 1)* lineHeight + V_DISPLAY/2
        if (drawStart < 0):
            drawStart = 0
        drawEnd = planeZ * lineHeight + V_DISPLAY/2
        if(drawEnd >= V_DISPLAY):
            drawEnd = V_DISPLAY - 1

        for vertInd in range(V_DISPLAY):
            if(drawStart < vertInd and vertInd < drawEnd):
                framebuffer[vertInd * H_DISPLAY + col] = game_state0.COLOR_LOOKUP[last_ray_head] # should hold the last wall hit
                if(side == 1):
                    # too dark, doesn't match image, commented out. Still like it though.
                    #framebuffer[vertInd * H_DISPLAY + col] = [(x >> 2) for x in framebuffer[vertInd * H_DISPLAY + col]]
                    framebuffer[vertInd * H_DISPLAY + col] = [(x & 0x0555) for x in framebuffer[vertInd * H_DISPLAY + col]]
            else:
                framebuffer[vertInd * H_DISPLAY + col] = game_state0.COLOR_LOOKUP[0] # draw a black screen elsewise


    filename="full_frame_2"
    with open(filename+".ppm", "w") as f:
        f.write(f"P3\n{H_DISPLAY} {V_DISPLAY}\n255\n")
        for pixel in framebuffer:
            f.write(f"{pixel[0]} {pixel[1]} {pixel[2]}\n")

    cocotb.log.info("wrote hdl/"+filename+".ppm")



@cocotb.test
async def test_generate_full_frame_3(dut):
    # all-black framebuffer; we only fill in what write_en actually gives us
    framebuffer = [[0, 0, 0] for _ in range(H_DISPLAY * V_DISPLAY)]

    columns_to_render = 1  # a couple columns is enough to spot a wiring bug
    cycle_budget = columns_to_render * V_DISPLAY
    
    Clock(dut.clk, 10, "ns").start()
    await reset(dut)


    for col in range(H_DISPLAY):
        # pos_load: 9-cycle burst. First cycle is just dda.sv noticing the
        # strobe - no byte is captured on it - then 8 bytes stream in:
        # posX_f[15:8..0], posY_f[15:8..0], dirX_f[15:8..0], dirY_f[15:8..0].
        posX_f, posY_f, dirX_f, dirY_f = 0x190c, 0x03c1, 0xff81, 0x00df

        dut.uio_in.value = 1 << UIO_POS_LOAD
        await RisingEdge(dut.clk)
        await Timer(1, "ns")
        dut.ui_in.value = (posX_f >> 8) & 0xFF
        await RisingEdge(dut.clk)
        await Timer(1, "ns")
        dut.ui_in.value = posX_f & 0xFF
        await RisingEdge(dut.clk)
        await Timer(1, "ns")
        dut.ui_in.value = (posY_f >> 8) & 0xFF
        await RisingEdge(dut.clk)
        await Timer(1, "ns")
        dut.ui_in.value = posY_f & 0xFF
        await RisingEdge(dut.clk)
        await Timer(1, "ns")
        dut.ui_in.value = (dirX_f >> 8) & 0xFF
        await RisingEdge(dut.clk)
        await Timer(1, "ns")
        dut.ui_in.value = dirX_f & 0xFF
        await RisingEdge(dut.clk)
        await Timer(1, "ns")
        dut.ui_in.value = (dirY_f >> 8) & 0xFF
        await RisingEdge(dut.clk)
        await Timer(1, "ns")
        dut.ui_in.value = dirY_f & 0xFF
        await RisingEdge(dut.clk)
        await Timer(1, "ns")
        dut.uio_in.value = 0
        dut.ui_in.value = 0

        # Service however many map_req rounds the walk needs - mapX then mapY
        # on uo_out while map_req is high, worldMap[mapX][mapY] placed on
        # ui_in the cycle after it drops - then collect the 5-byte
        # result_valid burst. Bounded so a stuck FSM fails loudly.
        result_bytes = []
        map_x = None
        last_ray_head = 0
        for _ in range(500):
            await RisingEdge(dut.clk)
            await Timer(1, "ns")
            uio_out = int(dut.uio_out.value)

            if (uio_out >> UIO_MAP_REQ) & 1:
                if map_x is None:
                    map_x = int(dut.uo_out.value)  # this cycle carries mapX
                else:
                    map_y = int(dut.uo_out.value)  # this cycle carries mapY
                    dut.ui_in.value = game_state0.worldMap[map_x][map_y]
                    last_ray_head = game_state0.worldMap[map_x][map_y]
                    map_x = None
            elif (uio_out >> UIO_RESULT_VALID) & 1:
                result_bytes.append(int(dut.uo_out.value))
                if len(result_bytes) == 3:
                    break
        else:
            assert False, "timed out waiting for result_valid burst"

        wall_hit = (result_bytes[0] >> 1) & 0xF
        side = result_bytes[0] & 1
        perpWallDist = (result_bytes[1] << 8) | result_bytes[2]

        await RisingEdge(dut.clk)
        await Timer(1, "ns")

        lineHeight = V_DISPLAY / from_fixed(perpWallDist)
        drawStart = (planeZ - 1)* lineHeight + V_DISPLAY/2
        if (drawStart < 0):
            drawStart = 0
        drawEnd = planeZ * lineHeight + V_DISPLAY/2
        if(drawEnd >= V_DISPLAY):
            drawEnd = V_DISPLAY - 1

        for vertInd in range(V_DISPLAY):
            if(drawStart < vertInd and vertInd < drawEnd):
                framebuffer[vertInd * H_DISPLAY + col] = game_state0.COLOR_LOOKUP[last_ray_head] # should hold the last wall hit
                if(side == 1):
                    # too dark, doesn't match image, commented out. Still like it though.
                    #framebuffer[vertInd * H_DISPLAY + col] = [(x >> 2) for x in framebuffer[vertInd * H_DISPLAY + col]]
                    framebuffer[vertInd * H_DISPLAY + col] = [(x & 0x0555) for x in framebuffer[vertInd * H_DISPLAY + col]]
            else:
                framebuffer[vertInd * H_DISPLAY + col] = game_state0.COLOR_LOOKUP[0] # draw a black screen elsewise


    filename="full_frame_3"
    with open(filename+".ppm", "w") as f:
        f.write(f"P3\n{H_DISPLAY} {V_DISPLAY}\n255\n")
        for pixel in framebuffer:
            f.write(f"{pixel[0]} {pixel[1]} {pixel[2]}\n")

    cocotb.log.info("wrote hdl/"+filename+".ppm")
