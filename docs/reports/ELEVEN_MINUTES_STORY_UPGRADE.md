# Eleven Minutes — story and production upgrade

This upgrade improves the reusable 3D example plan, not an already-rendered MP4. Existing project renders are not overwritten.

## Story changes

- The eleven-minute limit is tied explicitly to the dosa staying crisp.
- The causal timeline now moves through minutes 1, 2, 3, a visible six-minute passage, minute 9, and the final bite.
- The photography gag is staged as its own overhead/side camera montage.
- The phone handover is a supported prop-pass transition to Ammamma.
- The ending is a custom bite animation, with the spoken crunch aligned to its foley.

## New Blender film parts

| Part | Purpose |
|---|---|
| `dosa_delivery` | Waiter moves into the restaurant carrying the dosa; the customer notices it. |
| `dosa_photos` | Overhead and side views make the photo joke legible. |
| `dosa_time_lapse` | A clock advances while visible steam dissipates. |
| `dosa_bite` | A dosa piece travels to the boy's mouth and disappears on the bite. |

The dosa model also receives additional toasted surface detail. Procedural foley now includes footsteps for delivery, shutter sounds for the two photo angles, time-lapse ticks, and a signature crunch for the bite. These sounds are generated locally and do not require external assets or keys.

## Verification boundary

The plan and film-part metadata can be checked without Blender. The Blender 5.0.1 render still needs to be run on a machine with the Reel Studio runtime. Inspect the output frames for the waiter/plate hand position, phone screen orientation, steam visibility, and bite timing before describing the visual result as verified.
