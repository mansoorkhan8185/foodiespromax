from pathlib import Path

root = Path("/tmp/voice-src/offline-ai-audio-studio")
main = root / "src/main.js"
html_file = root / "index.html"
css_file = root / "src/style.css"

js = main.read_text()
if "import * as lamejs from '@breezystack/lamejs';" not in js:
    js = js.replace(
        "import { Rnnoise } from '@shiguredo/rnnoise-wasm';",
        "import { Rnnoise } from '@shiguredo/rnnoise-wasm';\nimport * as lamejs from '@breezystack/lamejs';"
    )
if "function floatToMp3(" not in js:
    mp3_fn = """
function floatToMp3(samples, sampleRate, bitrate = 128) {
  const encoder = new lamejs.Mp3Encoder(1, sampleRate, bitrate);
  const blockSize = 1152;
  const chunks = [];
  for (let offset = 0; offset < samples.length; offset += blockSize) {
    const length = Math.min(blockSize, samples.length - offset);
    const pcm = new Int16Array(length);
    for (let i = 0; i < length; i++) {
      const value = Math.max(-1, Math.min(1, samples[offset + i]));
      pcm[i] = value < 0 ? value * 0x8000 : value * 0x7fff;
    }
    const encoded = encoder.encodeBuffer(pcm);
    if (encoded.length) chunks.push(new Uint8Array(encoded));
  }
  const finalChunk = encoder.flush();
  if (finalChunk.length) chunks.push(new Uint8Array(finalChunk));
  return new Blob(chunks, { type: 'audio/mpeg' });
}
"""
    js = js.replace("function floatToWav(samples, sampleRate) {", mp3_fn + "\nfunction floatToWav(samples, sampleRate) {")
if "const mp3Blob = floatToMp3(" not in js:
    js = js.replace(
        "    const blob = floatToWav(audio.audio, audio.sampling_rate || 24000);",
        "    const sampleRate = audio.sampling_rate || 24000;\n    const blob = floatToWav(audio.audio, sampleRate);\n    const mp3Blob = floatToMp3(audio.audio, sampleRate, Number($('mp3-bitrate').value));"
    )
    js = js.replace(
        "    $('voice-download').href = currentVoiceUrl;\n    $('voice-result').classList.remove('hidden');",
        "    $('voice-download').href = currentVoiceUrl;\n    if (window.currentMp3Url) URL.revokeObjectURL(window.currentMp3Url);\n    window.currentMp3Url = URL.createObjectURL(mp3Blob);\n    $('voice-mp3-download').href = window.currentMp3Url;\n    $('voice-result').classList.remove('hidden');"
    )
main.write_text(js)

html = html_file.read_text()
old_voices = '''              <option value="af_heart">Heart — US Female</option>
              <option value="af_bella">Bella — US Female</option>
              <option value="af_sarah">Sarah — US Female</option>
              <option value="am_adam">Adam — US Male</option>
              <option value="am_michael">Michael — US Male</option>
              <option value="bf_emma">Emma — UK Female</option>
              <option value="bm_george">George — UK Male</option>'''
new_voices = '''              <optgroup label="American English — Female">
                <option value="af_heart">Heart — US Female (Recommended)</option>
                <option value="af_bella">Bella — US Female</option>
                <option value="af_sarah">Sarah — US Female</option>
                <option value="af_alloy">Alloy — US Female</option>
                <option value="af_aoede">Aoede — US Female</option>
                <option value="af_jessica">Jessica — US Female</option>
                <option value="af_kore">Kore — US Female</option>
                <option value="af_nicole">Nicole — US Female</option>
                <option value="af_nova">Nova — US Female</option>
                <option value="af_river">River — US Female</option>
                <option value="af_sky">Sky — US Female</option>
              </optgroup>
              <optgroup label="American English — Male">
                <option value="am_adam">Adam — US Male</option>
                <option value="am_michael">Michael — US Male</option>
                <option value="am_echo">Echo — US Male</option>
                <option value="am_eric">Eric — US Male</option>
                <option value="am_fenrir">Fenrir — US Male</option>
                <option value="am_liam">Liam — US Male</option>
                <option value="am_onyx">Onyx — US Male</option>
                <option value="am_puck">Puck — US Male</option>
                <option value="am_santa">Santa — US Male</option>
              </optgroup>
              <optgroup label="British English — Female">
                <option value="bf_emma">Emma — UK Female</option>
                <option value="bf_alice">Alice — UK Female</option>
                <option value="bf_isabella">Isabella — UK Female</option>
                <option value="bf_lily">Lily — UK Female</option>
              </optgroup>
              <optgroup label="British English — Male">
                <option value="bm_george">George — UK Male</option>
                <option value="bm_daniel">Daniel — UK Male</option>
                <option value="bm_fable">Fable — UK Male</option>
                <option value="bm_lewis">Lewis — UK Male</option>
              </optgroup>
              <optgroup label="Hindi — Devanagari">
                <option value="hf_alpha">Alpha — Hindi Female</option>
                <option value="hf_beta">Beta — Hindi Female</option>
                <option value="hm_omega">Omega — Hindi Male</option>
                <option value="hm_psi">Psi — Hindi Male</option>
              </optgroup>'''
if old_voices in html:
    html = html.replace(old_voices, new_voices)
if 'id="voice-mp3-download"' not in html:
    html = html.replace(
        '<a id="voice-download" class="download-btn" download="ai-voice.wav">WAV ڈاؤن لوڈ کریں</a>',
        '''<div class="download-options">
              <a id="voice-download" class="download-btn" download="ai-voice.wav">WAV ڈاؤن لوڈ کریں</a>
              <label class="bitrate-control" for="mp3-bitrate">MP3 کوالٹی
                <select id="mp3-bitrate" aria-label="MP3 bitrate"><option value="128" selected>128 kbps</option><option value="192">192 kbps</option></select>
              </label>
              <a id="voice-mp3-download" class="download-btn" download="ai-voice.mp3">MP3 ڈاؤن لوڈ کریں</a>
            </div>'''
    )
html = html.replace(
    "ابتدائی ورژن میں Kokoro کے ذریعے انگریزی US اور UK آوازیں۔ اردو نستعلیق TTS ابھی شامل نہیں؛ اسے درست تلفظ کی جانچ کے بعد ہی شامل کیا جائے گا۔",
    "اس ورژن میں Kokoro کے ذریعے انگریزی US/UK اور ہندی دیوناگری آوازیں دستیاب ہیں۔ اردو رسم الخط براہِ راست سپورٹ نہیں؛ اردو اسکرپٹ کو پہلے دیوناگری میں تبدیل کریں۔"
)
html = html.replace(
    "MP3 export integration to be enabled after package compatibility test",
    "MP3 export uses @breezystack/lamejs 1.2.7"
)
html_file.write_text(html)

css = css_file.read_text()
if ".download-options{" not in css:
    css = css.replace(
        ".download-btn{display:inline-block;background:#e3f1ff;color:#145b96;text-decoration:none;border-radius:9px;padding:8px 14px;font-size:13px}",
        ".download-options{display:flex;flex-wrap:wrap;align-items:center;gap:9px}.bitrate-control{display:flex;align-items:center;gap:6px;color:#64748b;font-size:12px}.bitrate-control select{border:1px solid #d9e2ec;border-radius:8px;padding:7px;background:#fff;color:#25364a}.download-btn{display:inline-block;background:#e3f1ff;color:#145b96;text-decoration:none;border-radius:9px;padding:8px 14px;font-size:13px}"
    )
css_file.write_text(css)

# Prompt helper: AI performs the text rewrite; this page does not claim to translate offline.
helper = r"""
<style>
#urdu-hindi-helper{margin:18px 0;padding:16px;border:1px solid #d9e4ef;border-radius:14px;background:#f8fbff;color:#243449}
#urdu-hindi-helper h3{margin:0 0 8px;font-size:17px}
#urdu-hindi-helper p{margin:6px 0 12px;font-size:13px;line-height:1.6;color:#53657a}
#urdu-hindi-helper textarea{width:100%;min-height:105px;box-sizing:border-box;padding:11px;border:1px solid #cbd5e1;border-radius:9px;background:white;color:#172033;font:14px/1.6 system-ui,sans-serif;resize:vertical}
#urdu-hindi-helper .uh-actions{display:flex;flex-wrap:wrap;gap:8px;margin:9px 0 14px}
#urdu-hindi-helper button{border:0;border-radius:9px;padding:9px 13px;background:#1769aa;color:white;font-weight:600}
#urdu-hindi-helper button.secondary{background:#e3edf7;color:#174b76}
#urdu-hindi-helper .uh-note{font-size:12px;color:#64748b}
</style>
<section id="urdu-hindi-helper">
  <h3>اردو اسکرپٹ کو ہندی آواز کے لیے تیار کریں</h3>
  <p>اردو متن نیچے لکھیں۔ پرامپٹ کاپی کرکے کسی AI کو دیں، اس کا تیار کردہ دیوناگری متن دوسرے باکس میں پیسٹ کریں، پھر اسے وائس والے باکس میں استعمال کریں۔</p>
  <label for="urdu-helper-source"><strong>آپ کا اردو اسکرپٹ</strong></label>
  <textarea id="urdu-helper-source" dir="auto" placeholder="اپنا اردو یا انگریزی اسکرپٹ یہاں پیسٹ کریں…"></textarea>
  <div class="uh-actions"><button type="button" id="urdu-helper-copy-prompt">پرامپٹ کاپی کریں</button></div>
  <label for="urdu-helper-output"><strong>AI سے حاصل شدہ دیوناگری متن</strong></label>
  <textarea id="urdu-helper-output" dir="auto" placeholder="AI کا جواب یہاں پیسٹ کریں…"></textarea>
  <div class="uh-actions"><button type="button" class="secondary" id="urdu-helper-copy-output">متن کاپی کریں</button></div>
  <div class="uh-note">نوٹ: یہ پرامپٹ متن کو دیوناگری میں ڈھالتا ہے؛ آواز بنانے کے لیے نیچے Hindi آواز منتخب کریں۔ تلفظ کو نمونہ سن کر جانچیں۔</div>
</section>
<script>
(() => {
  const source = document.getElementById('urdu-helper-source');
  const output = document.getElementById('urdu-helper-output');
  const prompt = [
    'Rewrite my script below in Hindi, written in Devanagari script, for a text-to-speech voice.',
    '',
    'Rules:',
    '1. Keep my meaning and my simple spoken style. Use everyday Hindustani words that people actually say, not heavy formal Hindi.',
    '2. Write every English word in Devanagari the way people say it (studio → स्टूडियो, account → अकाउंट, AI → ए आई). Do not leave any English letters.',
    '3. Write numbers as words.',
    '4. Use short sentences that end with । and add commas where I would pause.',
    '5. Give me only the final script, nothing else.',
    '',
    'My script:',
    ''
  ].join('\n');
  async function copyText(value) {
    if (!value.trim()) { alert('پہلے متن درج کریں۔'); return; }
    try { await navigator.clipboard.writeText(value); alert('کاپی ہوگیا۔'); }
    catch (_) {
      const temp = document.createElement('textarea');
      temp.value = value; document.body.appendChild(temp); temp.select();
      document.execCommand('copy'); temp.remove(); alert('کاپی ہوگیا۔');
    }
  }
  document.getElementById('urdu-helper-copy-prompt').addEventListener('click', () => copyText(prompt + source.value));
  document.getElementById('urdu-helper-copy-output').addEventListener('click', () => copyText(output.value));
  // Add a direct shortcut beside the existing English-script input label.
  const englishLabel = Array.from(document.querySelectorAll('label')).find(el =>
    /English script|انگریزی متن لکھیں/i.test(el.textContent || '')
  );
  if (englishLabel && !document.getElementById('urdu-voice-instructions-link')) {
    const jump = document.createElement('button');
    jump.type = 'button';
    jump.id = 'urdu-voice-instructions-link';
    jump.className = 'secondary';
    jump.textContent = 'اردو وائس بنانے کی ہدایات';
    jump.style.marginInlineStart = '10px';
    jump.addEventListener('click', () => {
      const section = document.getElementById('urdu-hindi-helper');
      section.scrollIntoView({ behavior: 'smooth', block: 'start' });
      document.getElementById('urdu-helper-source').focus({ preventScroll: true });
    });
    englishLabel.insertAdjacentElement('afterend', jump);
  }
})();
</script>
"""
if 'id="urdu-hindi-helper"' not in html:
    if "</body>" not in html:
        raise SystemExit("Could not find </body> for Urdu/Devanagari helper")
    html = html.replace("</body>", helper + "\n</body>", 1)
    html_file.write_text(html)

print("Patched AI Voice Studio: MP3/WAV export, Hindi voices, Urdu-to-Devanagari prompt helper.")
