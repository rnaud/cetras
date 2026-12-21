/* CETRAS core library, version 0.1.
 *
 * Genre-neutral building blocks for SNES games built with OpenSNES. Each
 * module is its own compilation unit; the linker drops what a game does not
 * call. Nothing in core/ may name a genre or a game, read a generated
 * project.h, or be switched on and off by a game's #define.
 *
 * Costs are measured on Luna (SlowROM) and listed in core/README.md.
 */
#ifndef CETRAS_CORE_H
#define CETRAS_CORE_H

#include <snes.h>

#define CETRAS_CORE_VERSION_MAJOR 0
#define CETRAS_CORE_VERSION_MINOR 1

#include "math.h"
#include "frame.h"
#include "input.h"
#include "sprite.h"
#include "fx.h"
#include "sfx.h"
#include "music.h"
#include "save.h"
#include "bcd.h"
#include "banner.h"
#include "hud.h"
#include "session.h"
#include "title.h"
#include "pool.h"
#include "bands.h"
#include "telemetry.h"
#include "entity.h"

#endif
