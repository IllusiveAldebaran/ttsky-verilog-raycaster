<!---

This file is used to generate your project datasheet. Please fill in the information below and delete any unused
sections.

You can also include images in this folder and reference them in the markdown. Each image must be less than
512 kb in size, and the combined size of all images must be less than 1 MB.
-->

## How it works

This project works to try to offload some of the Digital Differential Analysis logic used in raycasting. I originally built a project in C based on [Lode's Raycasting Tutorial](<https://lodev.org/cgtutor/raycasting.html>) and had the sudden opportunity to put this on a chip. So I gladly went to put it onto Tiny Tapeout with some major adjustments.

First of all it is intended to work alongside an FPGA as part of its design. There was no way I could fit all of a design on this. 

It uses 8.8 fixed precision. Used more bytes than that was too much.
The chip is initialized with coordinates and direction the player is facing in fixed precision. After that, it enters a loop of shooting calculating ray directions and enters an fsm loop of shooting the ray and querying the other end of the ports if the next coordinates are a hit or not. When al 640 rays are shot, it returns back to idling waiting for the next position and direction of the player.

It does not draw the walls. It does not store any information about the world it inhabits. And it does not run the game logic. Just focuses on the dda rays itself and their states.

## How to test

You can run `cocotb` scripts. Going to `test/` and running `make` should be enough to run tests. The last tests will generate images, `*.ppm` files. The images themselves are not tested. For testing correctness I viewed them myself and compared them to the C coded version, and then used those images on as reference. The first image, for example, only draws the leftmost column, so I would check for that sliver of a red column that hugs that left bound.

I have another repo with my version of Lode's raycaster where I also built all of the RTL and testing. This is where I built it. The files copied here, including the testing files, are copied over, so the naming conventions are strange enough that I just had some of them skipped when running `gl_test` github action.

## External hardware

For design testing an FPGA to use all ports is going to be necessary for wiriing up. Leave an FPGA design for viewing.
<!-- List external hardware used in your project (e.g. PMOD, LED display, etc), if any -->
