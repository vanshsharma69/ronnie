# Character

The original transparent sprout robot in assets/character/ronnie.png was generated for this project with ChatGPT image generation. It appears in the tray and panel. The desktop character is a related, independently drawn Qt design with a moving beacon. Its 128-unit drawing space is scaled by Qt in logical pixels. The shell uses #FACC15 and #FDE047 over #18181B. Rounded floating paddles, two boots, a blinking visor and a mouth that reacts to playback keep the animation legible at a small size.

State selects pose and light color. Drag and blink temporarily override pose. Idle caps repainting at 12 Hz, sleep stops the timer. Speech uses SAPI playback state, with a stylized waveform rather than phoneme matching. The desktop QA script renders each pose.

## Santa cap, walking and emotions

Ronnie wears a Santa cap (Settings → Appearance → Santa cap). Its floppy tip is driven by the same spring as the antenna, so it lags and swings after every move; the pompom carries the status light (teal listening, violet thinking, white notification).

Walking (Settings → Appearance → Walk around when idle) is a waddle cycle: feet alternate lifting and swinging, the body is lowest as each foot lands and highest as the feet pass (two bobs per cycle), rocks side to side, leans into the direction of travel, and the eyes look ahead. Stride is tied to speed so the feet don't slide. He never wanders while the chat panel is open, while busy, while a speech bubble is showing or while being dragged.

Idle habits: look around, hum, stretch, hop, wiggle, yawn, **bored** (sigh, slump, "…", foot tap), **peekaboo** (hands over the eyes, then one slides down to peek), **stroll**, and **hide** (walks to the nearest screen edge, slips mostly out of sight and peeks back; hovering brings him out with a start).

Reactions: **shy** when hovered for a while, **curious** (one raised brow, leans in) when the pointer returns after a quiet spell, **proud** with a confetti burst when a task finishes, **sad** when a request fails, **grumpy** when poked five times quickly or shaken while already dizzy, **scared** (shivering) on the emergency stop or a very hard throw, plus the existing happy, love (petting), dizzy, sleepy and surprised.
