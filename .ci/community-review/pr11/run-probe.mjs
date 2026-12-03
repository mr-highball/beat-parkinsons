// Execute only the freshly compiled maintainer-owned Pascal probe and pinned RTL.
import {readFile} from 'node:fs/promises';
import vm from 'node:vm';
const args = process.argv.slice(2);
function required(name) {
  const index = args.indexOf(name);
  if (index < 0 || !args[index + 1]) throw new Error('Missing ' + name);
  return args[index + 1];
}
const rtl = await readFile(required('--rtl'), 'utf8');
const program = await readFile(required('--program'), 'utf8');
const lines = [];
const context = vm.createContext({
  console: {log: (...values) => lines.push(values.join(' '))},
  process, setTimeout, clearTimeout
});
vm.runInContext(rtl + '\n' + program, context, {timeout: 120000});
const result = lines.join('\n').trimEnd();
if (!/^checks=199925$/m.test(result) || !/^sample-digest=334481898$/m.test(result)) {
  throw new Error('Owned probe did not reach its reviewed count/digest');
}
process.stdout.write(result + '\n');
