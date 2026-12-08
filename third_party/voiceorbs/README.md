Particles Orb from VoiceOrbs by Alexis Munoz, MIT license (see LICENSE).
Source: https://github.com/amunozdev/voiceorbs (commit 8b27999). Files copied unchanged, except three lines marked
"Morphious" in `orbe/particles-orb/particles-orb.tsx` (more and bigger dots, lower resolution cap).

`morph-orb.tsx` is Morphious's own wrapper. Rebuild `chatui/orb.js` after changing it:

    npm install --no-save react@19 react-dom@19 esbuild
    npx esbuild third_party/voiceorbs/morph-orb.tsx --bundle --minify --format=iife --jsx=automatic \
        --define:process.env.NODE_ENV='"production"' --outfile=chatui/orb.js
