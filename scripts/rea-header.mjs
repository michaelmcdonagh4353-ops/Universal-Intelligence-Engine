// Runs pinned REA readers against a short byte prefix supplied by UIE.
import { registerHooks } from 'node:module';
import { readFileSync } from 'node:fs';

const domain = new URL('../vendor/rea/src/domain/', import.meta.url);
registerHooks({resolve(specifier, context, next) {
  if (context.parentURL?.startsWith(domain.href) && specifier.startsWith('./') && specifier.endsWith('.js')) {
    return next(specifier.slice(0, -3) + '.ts', context);
  }
  return next(specifier, context);
}});
const bytes = readFileSync(0);
if (bytes.length > 64) throw Error('Expected a fixed header prefix');
if (bytes.subarray(0, 4).equals(Buffer.from([127,69,76,70]))) {
  const {readElfHeaderFacts} = await import(new URL('elfFixedHeader.ts', domain));
  const facts = readElfHeaderFacts(bytes);
  console.log(JSON.stringify(facts));
} else {
  const {readPngHeaderDimensions} = await import(new URL('pngHeader.ts', domain));
  const dims = readPngHeaderDimensions(bytes);
  console.log(JSON.stringify(dims ? {ok:true,value:dims} : {ok:false,error:'Invalid PNG image header or checksum'}));
}
