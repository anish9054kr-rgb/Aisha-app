import json, os, threading, urllib.request
from kivy.app import App
from kivy.clock import Clock
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.textinput import TextInput
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.scrollview import ScrollView

MODEL = "gemini-3.8-flash"
SYSTEM = "You are Jarvis. Reply in the same language the user uses, Hindi or English or Hinglish. Keep replies short."

def ask_gemini(key, text):
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent"
    body = {
        "systemInstruction": {"parts": [{"text": SYSTEM}]},
        "contents": [{"parts": [{"text": text}]}],
    }
    req = urllib.request.Request(
        url, json.dumps(body).encode(),
        {"Content-Type": "application/json", "x-goog-api-key": key})
    with urllib.request.urlopen(req, timeout=40) as r:
        data = json.loads(r.read())
    return data["candidates"][0]["content"]["parts"][0]["text"]

def speak(text):
    try:
        from jnius import autoclass, PythonJavaClass, java_method
        PA = autoclass("org.kivy.android.PythonActivity")
        TTS = autoclass("android.speech.tts.TextToSpeech")
        Locale = autoclass("java.util.Locale")

        class Init(PythonJavaClass):
            __javainterfaces__ = ["android/speech/tts/TextToSpeech$OnInitListener"]
            __javacontext__ = "app"
            def __init__(self, t):
                super().__init__()
                self.t = t
            @java_method("(I)V")
            def onInit(self, status):
                self.t[0].setLanguage(Locale("hi", "IN"))
                self.t[0].speak(text, TTS.QUEUE_FLUSH, None, "j")

        holder = [None]
        listener = Init(holder)
        holder[0] = TTS(PA.mActivity, listener)
        speak.keep = (holder, listener)
    except Exception as e:
        print("tts error", e)

class Jarvis(App):
    def build(self):
        self.key_file = os.path.join(self.user_data_dir, "key.txt")
        root = BoxLayout(orientation="vertical", padding=8, spacing=8)
        self.key_in = TextInput(hint_text="Gemini API key", multiline=False,
                                password=True, size_hint_y=None, height=100)
        if os.path.exists(self.key_file):
            self.key_in.text = open(self.key_file).read().strip()
        save = Button(text="Key save", size_hint_y=None, height=100)
        save.bind(on_release=self.save_key)
        self.log = Label(text="Jarvis ready.", size_hint_y=None,
                         halign="left", valign="top")
        self.log.bind(width=lambda *a: setattr(self.log, "text_size", (self.log.width, None)),
                      texture_size=lambda *a: setattr(self.log, "height", self.log.texture_size[1]))
        sv = ScrollView()
        sv.add_widget(self.log)
        self.inp = TextInput(hint_text="Type here / yahan likho", multiline=False,
                             size_hint_y=None, height=120)
        self.inp.bind(on_text_validate=self.send)
        row = BoxLayout(size_hint_y=None, height=120, spacing=8)
        b1 = Button(text="Send"); b1.bind(on_release=self.send)
        b2 = Button(text="Mic"); b2.bind(on_release=self.listen)
        row.add_widget(b1); row.add_widget(b2)
        for w in (self.key_in, save, sv, self.inp, row):
            root.add_widget(w)
        return root

    def save_key(self, *a):
        open(self.key_file, "w").write(self.key_in.text.strip())
        self.add("Key saved.")

    def add(self, t):
        self.log.text += "\n\n" + t

    def send(self, *a):
        q = self.inp.text.strip()
        if not q:
            return
        self.inp.text = ""
        self.add("You: " + q)
        threading.Thread(target=self.work, args=(q,), daemon=True).start()

    def work(self, q):
        try:
            ans = ask_gemini(self.key_in.text.strip(), q)
        except Exception as e:
            ans = "Error: " + str(e)
        Clock.schedule_once(lambda dt: self.add("Jarvis: " + ans))
        Clock.schedule_once(lambda dt: speak(ans))

    def listen(self, *a):
        try:
            from android.permissions import request_permissions, Permission
            request_permissions([Permission.RECORD_AUDIO])
            from plyer import stt
            stt.language = "hi-IN"
            stt.start()
            Clock.schedule_once(self.read_stt, 6)
        except Exception as e:
            self.add("Mic error: " + str(e))

    def read_stt(self, dt):
        from plyer import stt
        stt.stop()
        if stt.results:
            self.inp.text = stt.results[0]
            self.send()

Jarvis().run()
