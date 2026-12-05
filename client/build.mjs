import { build } from 'esbuild';
await build({entryPoints:['src/index.tsx'],bundle:true,minify:true,jsx:'automatic',
  define:{'process.env.NODE_ENV':'"production"'}, outfile:'../static/react-editor.js',legalComments:'eof'});
