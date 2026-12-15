# Permissions

Every permission has one of five modes. Set them in Settings → Permissions, or straight from any permission prompt.

| Mode | Meaning |
|---|---|
| Ask every time | Ronnie asks before each use (the default) |
| This session | Allowed until Ronnie quits, then back to asking |
| For 24 hours | Allowed for a day from when you chose it, then back to asking |
| Always | Allowed until you change it |
| Deny | Never allowed |

The prompt offers **Allow once** and **Don't allow**, plus **Don't ask again: This session · 24 hours · Always**. "Set all" on the Permissions page changes every category at once (Deny stays Deny unless you choose Ask). The tray's **Reset temporary permissions** returns every "This session" and "24 hours" grant to asking; "Always" and "Deny" stay.

Settings from earlier versions are migrated: "Always ask" becomes Ask every time, "Allow low risk" becomes Always (it used to be ignored for most categories), and an old "This session" becomes Ask every time.

## Always asks, whatever you choose

- PowerShell commands that delete, format, download-and-run, change security or run elevated (`Remove-Item`, `del`, `Format-Volume`, `iwr … | iex`, `-Verb RunAs`, `reg delete`, `Stop-Computer` and similar). The prompt offers only Allow once / Don't allow.
- Payment, password and OTP content is never typed, clicked or read out; password boxes are never typed into; Alt+F4 and Ctrl+Alt+Delete are never pressed.
- Pause actions, the emergency shortcut (Ctrl+Shift+F8 by default) and Stop block everything, including granted categories. Neither reverses input already delivered or requests already sent.

Careful categories (marked ⚠) are External screen, Files cleanup, Power, Run command and WhatsApp send: granting them lets Ronnie act without asking. Every decision is logged to the Activity page.
