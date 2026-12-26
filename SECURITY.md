# Security

- `.env` and `answers.toml` contain secrets. Git ignores both, keep it that way.
- Generated `.things` files may contain passwords. They are readable for owner and group only.
- Use a token of its own for the suite and delete it in the Main UI when the setup is finished.
- Do not switch off the certificate check for https. Set `OPENHAB_VERIFY` to your CA instead.
- The Hue script talks to the Bridge without checking its certificate, because the Bridge is
  identified by the button that you press.

Please report vulnerabilities privately with "Report a vulnerability" on the Security tab.
