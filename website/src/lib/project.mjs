import fs from 'node:fs';
import path from 'node:path';

export const SITE = 'https://getmeridian.org';
export const REPOSITORY = 'https://github.com/getmeridian/meridian';
export const PACKAGE = 'https://pypi.org/project/meridian-vpn/';

// The CLI bundler changes into website/ after importing this module.
export function projectVersion() {
  return fs.readFileSync(path.resolve('../VERSION'), 'utf8').trim();
}
