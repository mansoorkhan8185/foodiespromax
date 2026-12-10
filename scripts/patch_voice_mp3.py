from pathlib import Path
import json

root = Path("/tmp/voice-src/offline-ai-audio-studio")
main = root / "src/main.js"
html_file = root / "index.html"
css_file = root / "src/style.css"

js = main.read_text()

# Add a browser-side Hindi TTS pipeline alongside the English-only Kokoro model.
package_file = root / "package.json"
package_data = json.loads(package_file.read_text())
package_data.setdefault("dependencies", {})["@xenova/transformers"] = "2.17.2"
package_file.write_text(json.dumps(package_data, indent=2) + "\n")
if "import { pipeline as xenovaPipeline } from '@xenova/transformers';" not in js:
    js = js.replace("import { KokoroTTS } from 'kokoro-js';", "import { KokoroTTS } from 'kokoro-js';\nimport { pipeline as xenovaPipeline } from '@xenova/transformers';")
if "let hindiTtsPromise = null;" not in js:
    js = js.replace("let ttsPromise = null;", "let ttsPromise = null;\nlet hindiTtsPromise = null;")
if "async function loadHindiTTS()" not in js:
    js = js.replace("function setStatus(id, message, kind = '') {", "async function loadHindiTTS() {\n  if (!hindiTtsPromise) hindiTtsPromise = xenovaPipeline('text-to-speech', 'Xenova/mms-tts-hin');\n  return hindiTtsPromise;\n}\n\nfunction setStatus(id, message, kind = '') {")
if "const selectedVoice = $('voice').value;" not in js:
    js = js.replace(
        "    const tts = await loadTTS();",
        "    const selectedVoice = $('voice').value;\\n    const tts = selectedVoice === 'hi_mms' ? null : await loadTTS();"
    )
    js = js.replace(
        "    const audio = await tts.generate(text, { voice: $('voice').value, speed: Number($('speed').value) });",
        "    const audio = selectedVoice === 'hi_mms'\\n      ? await (await loadHindiTTS())(text)\\n      : await tts.generate(text, { voice: selectedVoice, speed: Number($('speed').value) });"
    )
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

# Add a preview action that generates a short sample using the selected voice and cached TTS model.
if "$('voice-preview').addEventListener" not in js:
    preview_js = r"""
$('voice-preview').addEventListener('click', async () => {
  const button = $('voice-preview');
  const voice = $('voice').value;
  const sample = voice === 'hi_mms'
    ? 'नमस्ते। यह चुनी हुई आवाज़ का छोटा सा नमूना है।'
    : 'Hello! This is a short sample of the selected voice. You can listen before creating your full audio.';
  setBusy(button, true, 'نمونہ تیار ہو رہا ہے…');
  $('voice-preview-audio').classList.add('hidden');
  try {
    setStatus('voice-preview-status', 'آواز کا مختصر نمونہ تیار ہو رہا ہے…');
    const audio = voice === 'hi_mms'
      ? await (await loadHindiTTS())(sample)
      : await (await loadTTS()).generate(sample, { voice, speed: Number($('speed').value) });
    const blob = floatToWav(audio.audio, audio.sampling_rate || 24000);
    if (window.currentVoicePreviewUrl) URL.revokeObjectURL(window.currentVoicePreviewUrl);
    window.currentVoicePreviewUrl = URL.createObjectURL(blob);
    const player = $('voice-preview-audio');
    player.src = window.currentVoicePreviewUrl;
    player.classList.remove('hidden');
    setStatus('voice-preview-status', 'نمونہ تیار ہے۔ سننے کے لیے پلے دبائیں۔', 'success');
  } catch (err) {
    console.error(err);
    setStatus('voice-preview-status', 'نمونہ نہیں بن سکا: ' + (err?.message || err), 'error');
  } finally {
    setBusy(button, false);
  }
});
"""
    js = js.replace("$('audio-file').addEventListener('change', (e) => {", preview_js + "\n$('audio-file').addEventListener('change', (e) => {", 1)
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
                <option value="hi_mms">Hindi — Natural single voice</option>
              </optgroup>'''
if old_voices in html:
    html = html.replace(old_voices, new_voices)

# Add a quick sample-listening control next to the voice selector.
if 'id="voice-preview"' not in html:
    preview_markup = """<div class="voice-preview-controls">
              <button type="button" id="voice-preview" class="secondary-btn">🔊 آواز کا نمونہ سنیں <span>Preview voice</span></button>
              <div id="voice-preview-status" class="status" role="status" aria-live="polite"></div>
              <audio id="voice-preview-audio" class="hidden" controls preload="none" aria-label="Voice sample preview"></audio>
            </div>"""
    voice_select_start = html.find('<select id="voice"')
    voice_select_close = html.find('</select>', voice_select_start)
    if voice_select_start < 0 or voice_select_close < 0:
        raise SystemExit("Could not find voice selector location for preview controls")
    voice_select_close += len('</select>')
    html = html[:voice_select_close] + chr(10) + '            ' + preview_markup + html[voice_select_close:]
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
if ".voice-preview-controls{" not in css:
    css += """
.voice-preview-controls{display:grid;grid-template-columns:1fr;gap:7px;margin-top:10px}
.voice-preview-controls .secondary-btn{display:inline-flex;align-items:center;justify-content:center;gap:8px;width:100%;background:#eaf2ff;color:#174d9f;border:1px solid #cbdcf5;border-radius:10px;padding:10px 14px;font-weight:700;cursor:pointer}
.voice-preview-controls .secondary-btn span{font-size:12px;opacity:.75}
.voice-preview-controls audio{width:100%;margin-top:5px}
.voice-preview-controls .status{font-size:12px;min-height:18px}
"""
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


# Move the Urdu helper in the live DOM before the privacy/information sections.
# This avoids changing the source HTML nesting and keeps the original voice controls intact.
relocate_helper = r"""<script>
(() => {
  const moveHelper = () => {
    const helper = document.getElementById('urdu-hindi-helper');
    if (!helper) return;
    const headings = Array.from(document.querySelectorAll('h1,h2,h3,h4'));
    const privacyHeading = headings.find(h => /پرائیویسی|privacy/i.test(h.textContent || ''));
    if (!privacyHeading) return;
    const target = privacyHeading.closest('section,article') || privacyHeading.parentElement;
    if (target && target.parentNode && target !== helper) {
      target.parentNode.insertBefore(helper, target);
    }
  };
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', moveHelper, { once: true });
  } else {
    moveHelper();
  }
})();
</script>
"""
if 'id="urdu-helper-position-fix"' not in html:
    html = html.replace("</body>", relocate_helper + "\n</body>", 1)
    html_file.write_text(html)

# Full-page visual refresh and English/Urdu language switch.
# Applied after the original app markup so existing audio controls and IDs remain intact.
ui_upgrade = r"""
<style>
:root{--av-ink:#17243b;--av-muted:#64748b;--av-blue:#2563eb;--av-blue2:#0f4c81;--av-line:#dce5f0;--av-bg:#f3f7fc}
html{scroll-behavior:smooth}
body{background:radial-gradient(ellipse at 10% 0%,#e8f2ff 0,transparent 42%),linear-gradient(180deg,#f7faff,#eef4fb)!important;color:var(--av-ink)!important;font-family:Inter,ui-sans-serif,system-ui,-apple-system,"Segoe UI",sans-serif!important}
body>*,main,header,footer{box-sizing:border-box}
body{line-height:1.6}
body :is(main,.container,.app,.wrapper,.content,.card,.panel,.section,.tool-container){max-width:980px}
body :is(.card,.panel,.section,.tool-container,#urdu-hindi-helper){border-radius:18px!important}
body :is(.card,.panel,.section,.tool-container){background:#fff!important;border:1px solid var(--av-line)!important;box-shadow:0 10px 30px rgba(25,55,95,.07)!important;padding:clamp(14px,3vw,24px)!important;margin-block:14px!important}
body :is(h1,h2,h3){color:#142b49;line-height:1.25;letter-spacing:-.02em}
body h1{font-size:clamp(25px,5vw,38px)!important}
body h2{font-size:clamp(20px,4vw,27px)!important}
body :is(button,.btn,.download-btn,[type=submit]){border:0!important;border-radius:11px!important;padding:11px 16px!important;font-weight:700!important;cursor:pointer;transition:transform .15s,box-shadow .15s}
body :is(button,.btn,[type=submit]){background:linear-gradient(135deg,#2563eb,#174a9b)!important;color:#fff!important;box-shadow:0 5px 14px rgba(37,99,235,.18)}
body :is(button,.btn,[type=submit]):active{transform:translateY(1px)}
body :is(input,textarea,select){max-width:100%;border:1px solid #cbd7e5!important;border-radius:11px!important;padding:11px 12px!important;background:#fff!important;color:#17243b!important;font:inherit!important}
body textarea{min-height:120px}
body :is(label,p,small){line-height:1.65}
#av-language-switch{position:sticky;top:8px;z-index:9999;display:flex;align-items:center;justify-content:space-between;gap:12px;margin:12px auto;padding:9px 12px;max-width:940px;border:1px solid #dbe7f5;border-radius:14px;background:rgba(255,255,255,.94);box-shadow:0 6px 20px rgba(23,50,82,.10);backdrop-filter:blur(10px)}
#av-language-switch strong{font-size:13px;color:#334155}
#av-language-switch .av-switch-actions{display:flex;gap:6px}
#av-language-switch button{padding:7px 13px!important;min-width:66px;background:#edf3fb!important;color:#24466d!important;box-shadow:none!important}
#av-language-switch button[aria-pressed=true]{background:#1d5fba!important;color:white!important}
#urdu-hindi-helper{background:linear-gradient(145deg,#f4f9ff,#fff)!important;border-color:#cbdcf0!important;box-shadow:0 8px 24px rgba(23,65,110,.07)}
#urdu-hindi-helper textarea{font:15px/1.8 system-ui,sans-serif}
[dir=rtl] body{text-align:right}
[dir=rtl] #av-language-switch{direction:rtl}
[dir=rtl] #urdu-hindi-helper textarea{text-align:right}
@media(max-width:600px){#av-language-switch{margin:8px 10px;top:5px}body :is(.card,.panel,.section,.tool-container){padding:14px!important}body :is(button,.btn,[type=submit]){max-width:100%}}
</style>
<div id="av-language-switch" role="group" aria-label="Page language">
  <strong id="av-language-caption">Page language / صفحے کی زبان</strong>
  <div class="av-switch-actions">
    <button type="button" id="av-refresh-page">پیج اپڈیٹ کریں</button>
    <button type="button" id="av-lang-en" aria-pressed="false">English</button>
    <button type="button" id="av-lang-ur" aria-pressed="true">اردو</button>
  </div>
</div>
<script>
document.addEventListener("DOMContentLoaded", () => {
  const translations = {
    "AI Voice Studio":"اے آئی وائس اسٹوڈیو","Update page":"پیج اپڈیٹ کریں","Update page (keep voice models)":"پیج اپڈیٹ کریں (وائس ماڈلز محفوظ رہیں گے)",
    "Text to Speech":"متن سے آواز بنائیں","Text to speech":"متن سے آواز بنائیں","Enter your text":"اپنا متن یہاں لکھیں","Enter text here":"اپنا متن یہاں لکھیں","Type or paste your text here":"اپنا متن یہاں لکھیں یا پیسٹ کریں",
    "Select Voice":"آواز منتخب کریں","Choose a voice":"آواز منتخب کریں","Voice":"آواز","Language":"زبان","Speed":"رفتار","Generate":"آواز بنائیں","Generate Voice":"آواز بنائیں","Generate Speech":"آواز بنائیں","Create Audio":"آڈیو بنائیں","Listen":"سنیں","Preview":"نمونہ سنیں","Play":"چلائیں","Pause":"روکیں",
    "Download":"ڈاؤن لوڈ کریں","Download Audio":"آڈیو ڈاؤن لوڈ کریں","Download WAV":"WAV ڈاؤن لوڈ کریں","Download MP3":"MP3 ڈاؤن لوڈ کریں","Audio Settings":"آواز کی ترتیبات","Settings":"ترتیبات","Voice Settings":"آواز کی ترتیبات","Choose language":"زبان منتخب کریں","English":"انگریزی","Hindi":"ہندی","Loading":"لوڈ ہو رہا ہے","Loading model...":"ماڈل لوڈ ہو رہا ہے...","Please wait":"براہِ کرم انتظار کریں","Ready":"تیار ہے","Clear":"صاف کریں","Reset":"دوبارہ ترتیب دیں","Copy":"کاپی کریں","Copy text":"متن کاپی کریں","MP3 Quality":"MP3 کوالٹی","WAV Download":"WAV ڈاؤن لوڈ کریں","English script":"انگریزی متن","Your text":"آپ کا متن","Text":"متن","Output":"نتیجہ","Audio":"آڈیو","Download your audio":"اپنی آڈیو ڈاؤن لوڈ کریں","Urdu script to Hindi voice":"اردو متن کو ہندی آواز کے لیے تیار کریں","Prepare Urdu text for Hindi voice":"اردو متن کو ہندی آواز کے لیے تیار کریں"
  };
  const englishTranslations = {
    "پیج اپڈیٹ کریں (وائس ماڈلز محفوظ رہیں گے)":"Update page (keep voice models)","پیج اپڈیٹ کریں":"Update page","صفحے کی زبان":"Page language",
    "اے آئی وائس اسٹوڈیو":"AI Voice Studio","آپ کے براؤزر میں پروسیسنگ":"Processed in your browser","مفت · بغیر اکاؤنٹ · بغیر API Key":"Free · No account · No API key",
    "اپنی آواز بنائیں، اپنی آڈیو صاف کریں":"Create voiceovers and clean your audio","انگریزی AI وائس اوور تیار کریں یا اپنی ریکارڈنگ سے پس منظر کا شور کم کریں۔":"Create English AI voiceovers or reduce background noise in your recordings.",
    "آواز بنائیں":"Generate voice","آواز صاف کریں":"Clean audio","AI آواز منتخب کریں":"Select AI voice","آواز کی رفتار":"Voice speed",
    "اپنا انگریزی متن لکھیں":"Enter your English script","اردو وائس بنانے کی ہدایات":"Instructions for creating an Urdu voice","مثال":"Example","صاف کریں":"Clear",
    "زیادہ سے زیادہ 5,000 حروف":"Up to 5,000 characters","آڈیو تیار کریں":"Generate audio",
    "پہلی مرتبہ AI ماڈل ڈاؤن لوڈ ہوگا (تقریباً 80–100 MB یا اس سے زیادہ، براؤزر کی کیش کے مطابق)۔ Wi-Fi استعمال کریں۔":"The AI model downloads the first time (approximately 80–100 MB or more, depending on browser cache). Use Wi-Fi.",
    "پرائیویسی":"Privacy","ٹیکسٹ اور اپلوڈ کی گئی ریکارڈنگ کسی ایپ سرور کو نہیں بھیجی جاتی۔ AI ماڈل پہلی مرتبہ Hugging Face سے براؤزر میں ڈاؤن لوڈ ہوگا۔":"Your text and uploaded recordings are not sent to an app server. The AI model downloads from Hugging Face to your browser the first time.",
    "زبانوں کی سپورٹ":"Language support","اس ورژن میں Kokoro کے ذریعے انگریزی US/UK اور ہندی دیوناگری آوازیں دستیاب ہیں۔ اردو رسم الخط براہِ راست سپورٹ نہیں؛ اردو اسکرپٹ کو پہلے دیوناگری میں تبدیل کریں۔":"This version provides English US/UK and Hindi Devanagari voices through Kokoro. Urdu script is not directly supported; convert Urdu text to Devanagari first.",
    "اوپن سورس کریڈٹس اور لائسنس":"Open-source credits and licenses","اردو اسکرپٹ کو ہندی آواز کے لیے تیار کریں":"Prepare Urdu script for a Hindi voice",
    "اردو متن نیچے لکھیں۔ پرامپٹ کاپی کرکے کسی AI کو دیں، اس کا تیار کردہ دیوناگری متن دوسرے باکس میں پیسٹ کریں، پھر اسے وائس والے باکس میں استعمال کریں۔":"Enter your Urdu text below. Copy the prompt and give it to an AI. Paste the Devanagari text it generates into the second box, then use it in the voice input.",
    "آپ کا اردو اسکرپٹ":"Your Urdu script","پرامپٹ کاپی کریں":"Copy prompt","AI سے حاصل شدہ دیوناگری متن":"Devanagari text generated by AI","متن کاپی کریں":"Copy text",
    "نوٹ: یہ پرامپٹ متن کو دیوناگری میں ڈھالتا ہے؛ آواز بنانے کے لیے نیچے Hindi آواز منتخب کریں۔ تلفظ کو نمونہ سن کر جانچیں۔":"Note: This prompt converts text to Devanagari. Select a Hindi voice below to generate audio. Check pronunciation with a preview.",
    "انگریزی متن":"English script","متن":"Text","نتیجہ":"Output","سنیں":"Listen","چلائیں":"Play","روکیں":"Pause","ڈاؤن لوڈ کریں":"Download","آڈیو ڈاؤن لوڈ کریں":"Download audio",
    "آواز منتخب کریں":"Select voice","زبان منتخب کریں":"Select language","رفتار":"Speed","ترتیبات":"Settings","آواز کی ترتیبات":"Voice settings","ماڈل لوڈ ہو رہا ہے...":"Loading model...","لوڈ ہو رہا ہے":"Loading","تیار ہے":"Ready","ہندی":"Hindi","انگریزی":"English","کاپی کریں":"Copy","دوبارہ ترتیب دیں":"Reset","نمونہ سنیں":"Preview","آڈیو":"Audio"
  };
  const originalText = new WeakMap(), lastText = new WeakMap();
  const originalAttrs = new WeakMap(), lastAttrs = new WeakMap();
  const textNodes = new Set(), attrElements = new Set();
  let current = "ur", writing = false;
  const replaceTerms = (value,dictionary) => {
    const trimmed=value.trim();
    if(dictionary[trimmed]) return value.replace(trimmed,dictionary[trimmed]);
    let out=value;
    Object.keys(dictionary).sort((a,b)=>b.length-a.length).forEach(k=>{if(out.includes(k))out=out.replaceAll(k,dictionary[k]);});
    return out;
  };
  const translate = value => current==="ur" ? replaceTerms(value,translations) : replaceTerms(value,englishTranslations);
  const eligible = n => n && n.parentElement && !n.parentElement.closest("script,style,textarea,code,pre,#av-language-switch");
  function applyText(n) {
    if(!originalText.has(n)||!n.isConnected)return;
    const value=translate(originalText.get(n));
    if(n.nodeValue!==value){writing=true;n.nodeValue=value;lastText.set(n,value);writing=false;}
    else lastText.set(n,value);
  }
  function scan(root) {
    if(!root)return;
    const walker=document.createTreeWalker(root,NodeFilter.SHOW_TEXT); let n;
    while((n=walker.nextNode())) if(eligible(n)){
      if(!originalText.has(n)){originalText.set(n,n.nodeValue);textNodes.add(n);}
      applyText(n);
    }
    const els=[];
    if(root.nodeType===1&&root.matches&&root.matches("input,textarea,button,[aria-label],[title]"))els.push(root);
    if(root.querySelectorAll)els.push(...root.querySelectorAll("input,textarea,button,[aria-label],[title]"));
    for(const el of els){
      let saved=originalAttrs.get(el);if(!saved){saved={};originalAttrs.set(el,saved);attrElements.add(el);}
      let last=lastAttrs.get(el);if(!last){last={};lastAttrs.set(el,last);}
      for(const a of ["placeholder","aria-label","title"])if(el.hasAttribute(a)){
        if(!(a in saved))saved[a]=el.getAttribute(a);
        const value=current==="ur"?translate(saved[a]):saved[a];
        if(el.getAttribute(a)!==value){el.setAttribute(a,value);last[a]=value;}else last[a]=value;
      }
    }
  }
  function setLanguage(lang){
    current=lang;const rtl=lang==="ur";
    document.documentElement.lang=rtl?"ur":"en";
    document.documentElement.dir=rtl?"rtl":"ltr";document.body.dir=rtl?"rtl":"ltr";
    textNodes.forEach(applyText);
    attrElements.forEach(el=>{const saved=originalAttrs.get(el)||{},last=lastAttrs.get(el)||{};
      Object.keys(saved).forEach(a=>{const v=translate(saved[a]);if(el.getAttribute(a)!==v){el.setAttribute(a,v);last[a]=v;}});
    });
    document.getElementById("av-lang-en").setAttribute("aria-pressed",String(lang==="en"));
    document.getElementById("av-lang-ur").setAttribute("aria-pressed",String(lang==="ur"));
    document.getElementById("av-language-caption").textContent=rtl?"صفحے کی زبان":"Page language";
    try{localStorage.setItem("ai-voice-language",lang);}catch(e){}
  }
  scan(document.body);
  const observer=new MutationObserver(records=>{
    for(const rec of records){
      if(rec.type==="childList")rec.addedNodes.forEach(n=>{if(n.nodeType===1)scan(n);else if(n.nodeType===3&&eligible(n)){originalText.set(n,n.nodeValue);textNodes.add(n);applyText(n);}});
      else if(rec.type==="characterData"&&eligible(rec.target)){
        const n=rec.target;if(writing||(lastText.has(n)&&n.nodeValue===lastText.get(n)))continue;
        originalText.set(n,n.nodeValue);textNodes.add(n);applyText(n);
      } else if(rec.type==="attributes"){
        const el=rec.target,a=rec.attributeName;if(!["placeholder","aria-label","title"].includes(a))continue;
        let saved=originalAttrs.get(el);if(!saved){saved={};originalAttrs.set(el,saved);attrElements.add(el);}
        let last=lastAttrs.get(el);if(!last){last={};lastAttrs.set(el,last);}
        const value=el.getAttribute(a);if(last[a]===value)continue;
        if(value!==null)saved[a]=value;
        const next=value!==null?translate(value):value;
        if(next!==value){el.setAttribute(a,next);last[a]=next;}
      }
    }
  });
  observer.observe(document.body,{subtree:true,childList:true,characterData:true,attributes:true,attributeFilter:["placeholder","aria-label","title"]});
  document.getElementById("av-refresh-page").addEventListener("click",()=>{
    const freshUrl=new URL(window.location.href);freshUrl.searchParams.set("page-refresh",String(Date.now()));window.location.replace(freshUrl.toString());
  });
  document.getElementById("av-lang-en").addEventListener("click",()=>setLanguage("en"));
  document.getElementById("av-lang-ur").addEventListener("click",()=>setLanguage("ur"));
  let preferred="ur";try{preferred=localStorage.getItem("ai-voice-language")||"ur";}catch(e){}
  setLanguage(preferred==="en"?"en":"ur");
});;
</script>
"""
ui_upgrade = ui_upgrade.replace("</style>", "\n/* Reference-inspired premium layout: calm blue palette, clear hierarchy, touch-friendly controls. */\n:root{--av-ink:#14243b;--av-muted:#65758b;--av-blue:#245fce;--av-blue-deep:#17479e;--av-border:#dce6f2;--av-surface:#fff;--av-soft:#f2f7ff}\nbody{min-height:100vh;background:radial-gradient(ellipse at 50% -12%,rgba(195,220,255,.62),transparent 46%),#f4f7fc!important;color:var(--av-ink)!important}\nbody:before{content:\"\";display:block;height:5px;background:linear-gradient(90deg,#17479e,#3e83ed,#7db6ff)}\nbody :is(main,#app,.app,.app-shell,.app-container,.container,.wrapper,.content,.page-content){width:min(100% - 28px,900px)!important;max-width:900px!important;margin-inline:auto!important}\nbody :is(main,#app,.app,.app-shell,.app-container,.container,.wrapper){padding-block:14px 34px}\nbody :is(header,.site-header,.app-header){max-width:900px;margin:0 auto 18px;padding:16px 18px!important;border:1px solid var(--av-border);border-radius:18px;background:rgba(255,255,255,.88);box-shadow:0 8px 26px rgba(24,54,92,.06)}\nbody :is(main,#app,.app,.app-shell,.app-container) h1{font-size:clamp(27px,5vw,40px)!important;font-weight:850!important;letter-spacing:-.04em!important;color:#142b4a!important;margin:8px 0 10px!important}\nbody :is(main,#app,.app,.app-shell,.app-container)>p:first-of-type{max-width:720px;color:#5b6b82;font-size:15px;line-height:1.85}\nbody :is(.card,.panel,.section,.tool-container,.voice-card,.audio-card,.settings-card,[class*=\"voice-panel\"],[class*=\"tool-card\"]){background:var(--av-surface)!important;border:1px solid var(--av-border)!important;border-radius:20px!important;box-shadow:0 12px 34px rgba(24,54,92,.075)!important;padding:clamp(16px,3vw,25px)!important;margin:15px 0!important}\nbody :is(button,.btn,.download-btn,[type=submit],[role=tab]){min-height:43px;border-radius:12px!important;font-weight:750!important;letter-spacing:.005em}\nbody :is(button,.btn,[type=submit]){background:linear-gradient(135deg,#2b70e4,#174da9)!important;color:#fff!important;box-shadow:0 6px 16px rgba(37,99,220,.18)!important}\nbody :is(button,.btn,[type=submit]):hover{filter:brightness(1.04)}\nbody :is([role=tab],[aria-selected=true],.active-tab,.tab.active){background:#eaf2ff!important;color:#174da9!important;border:1px solid #c9dcfb!important;box-shadow:none!important}\nbody :is(input,textarea,select){width:100%;max-width:100%;min-height:44px;box-sizing:border-box;border:1px solid #cfdae8!important;border-radius:12px!important;background:#fbfdff!important;padding:11px 13px!important;color:#172a45!important;outline:none;box-shadow:inset 0 1px 2px rgba(20,40,70,.025)}\nbody textarea{min-height:155px!important;line-height:1.8!important;resize:vertical}\nbody :is(input,textarea,select):focus{border-color:#6a9ce9!important;box-shadow:0 0 0 4px rgba(55,119,220,.12)!important;background:#fff!important}\nbody label{display:block;color:#263c59;font-size:14px;font-weight:750;margin:12px 0 7px}\nbody :is(small,.hint,.help-text,.description){color:var(--av-muted);line-height:1.7}\nbody :is(.download-btn,a.download-btn){background:#eaf2ff!important;color:#174d9f!important;border:1px solid #cbdcf5!important;box-shadow:none!important}\nbody :is(progress,.progress,[role=progressbar]){width:100%;height:11px;border-radius:99px;overflow:hidden;accent-color:#2869d4}\nbody progress::-webkit-progress-bar{background:#e7edf6;border-radius:99px}\nbody progress::-webkit-progress-value{background:linear-gradient(90deg,#2c6dd5,#64a2f4);border-radius:99px}\nbody :is(.progress-bar,.progress-fill){border-radius:99px;background:linear-gradient(90deg,#2c6dd5,#64a2f4)}\nbody :is(.status,.loading-status,.progress-text){color:#24569c;font-weight:700}\n#av-language-switch{max-width:900px!important;border:1px solid #d8e4f2!important;border-radius:15px!important;padding:9px 12px!important;background:rgba(255,255,255,.96)!important;box-shadow:0 7px 22px rgba(24,54,92,.09)!important}\n#av-language-switch strong{font-size:13px;color:#52647d}\n#av-language-switch button{min-height:36px!important;border-radius:10px!important;padding:6px 12px!important}\n#av-language-switch #av-refresh-page{background:#f0f5fc!important;color:#315274!important;border:1px solid #dbe5f0!important}\n#urdu-hindi-helper{margin-top:22px!important;padding:clamp(17px,3vw,25px)!important;border:1px solid #cbdcf1!important;border-radius:20px!important;background:linear-gradient(145deg,#f0f6ff,#fff 68%)!important;box-shadow:0 12px 30px rgba(24,54,92,.06)!important}\n#urdu-hindi-helper h3{font-size:20px!important;color:#173b69!important}\n#urdu-hindi-helper p{font-size:14px!important;line-height:1.85!important}\n#urdu-hindi-helper button{min-height:42px!important}\nbody :is(footer,.site-footer){margin:30px auto 0!important;padding:24px 16px!important;border-top:1px solid var(--av-border);color:#708097;text-align:center;font-size:13px}\n@media(max-width:600px){\n body :is(main,#app,.app,.app-shell,.app-container,.container,.wrapper,.content,.page-content){width:calc(100% - 20px)!important}\n body :is(header,.site-header,.app-header){padding:13px!important;border-radius:15px}\n body :is(.card,.panel,.section,.tool-container,.voice-card,.audio-card,.settings-card,[class*=\"voice-panel\"],[class*=\"tool-card\"]){padding:15px!important;border-radius:16px!important}\n #av-language-switch{margin:8px 10px!important;gap:7px!important}\n #av-language-switch strong{font-size:11px}\n #av-language-switch button{min-width:0!important;padding:6px 9px!important;font-size:12px!important}\n body :is(button,.btn,[type=submit]){min-height:44px}\n}\n" + "</style>", 1)

if 'id="av-language-switch"' not in html:
    body_start = html.lower().find("<body")
    if body_start < 0: raise SystemExit("Could not find body start for language switch")
    body_open_end = html.find(">", body_start)
    if body_open_end < 0: raise SystemExit("Could not find body opening tag end")
    html = html[:body_open_end + 1] + "\n" + ui_upgrade + html[body_open_end + 1:]
    html_file.write_text(html)

print("Patched AI Voice Studio: MP3/WAV export, Hindi voices, Urdu-to-Devanagari prompt helper.")
