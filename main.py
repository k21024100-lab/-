import os, shutil, time, struct, hashlib
from kivy.app import App
from kivy.clock import Clock
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.scrollview import ScrollView
from kivy.uix.carousel import Carousel
from kivy.uix.image import Image
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.widget import Widget
from kivy.graphics import Color, Ellipse, RoundedRectangle, Rectangle, Line
from kivy.core.window import Window
Window.clearcolor=(0,0,0,1)
FONT="/system/fonts/NotoNaskhArabic-Regular.ttf"
if not os.path.exists(FONT): FONT="Roboto"
def ar(t):
    try:
        import arabic_reshaper
        return "\n".join(arabic_reshaper.reshape(x)[::-1] for x in t.split("\n"))
    except Exception: return t
def lab(t,**k):
    k.setdefault("color",(1,1,1,1))
    return Label(text=ar(t),font_name=FONT,**k)
def duration(p):
    try:
        with open(p,"rb") as f: data=f.read(200000)
        i=data.find(b"mvhd")
        if i<0: return ""
        if data[i+4]==1: scale,dur=struct.unpack(">IQ",data[i+24:i+36])
        else: scale,dur=struct.unpack(">II",data[i+16:i+24])
        s=int(dur/scale); return "%d:%02d"%(s//60,s%60)
    except Exception: return ""
def fmt(ms):
    s=int(ms/1000); return "%d:%02d"%(s//60,s%60)
try:
    from jnius import autoclass, PythonJavaClass, java_method
    class Run(PythonJavaClass):
        __javainterfaces__=["java/lang/Runnable"]
        __javacontext__="app"
        def __init__(self,fn):
            super().__init__(); self.fn=fn
        @java_method("()V")
        def run(self):
            self.fn()
    class Click(PythonJavaClass):
        __javainterfaces__=["android/view/View$OnClickListener"]
        __javacontext__="app"
        def __init__(self,fn):
            super().__init__(); self.fn=fn
        @java_method("(Landroid/view/View;)V")
        def onClick(self,view):
            Clock.schedule_once(lambda dt:self.fn(),0)
    class Prepared(PythonJavaClass):
        __javainterfaces__=["android/media/MediaPlayer$OnPreparedListener"]
        __javacontext__="app"
        def __init__(self,fn):
            super().__init__(); self.fn=fn
        @java_method("(Landroid/media/MediaPlayer;)V")
        def onPrepared(self,mp):
            self.fn(mp)
    class SurfaceListener(PythonJavaClass):
        __javainterfaces__=["android/view/TextureView$SurfaceTextureListener"]
        __javacontext__="app"
        def __init__(self,fn):
            super().__init__(); self.fn=fn
        @java_method("(Landroid/graphics/SurfaceTexture;II)V")
        def onSurfaceTextureAvailable(self,surface,w,h):
            self.fn(surface,w,h)
        @java_method("(Landroid/graphics/SurfaceTexture;II)V")
        def onSurfaceTextureSizeChanged(self,surface,w,h):
            pass
        @java_method("(Landroid/graphics/SurfaceTexture;)Z")
        def onSurfaceTextureDestroyed(self,surface):
            return True
        @java_method("(Landroid/graphics/SurfaceTexture;)V")
        def onSurfaceTextureUpdated(self,surface):
            pass
except Exception:
    Run=None; Click=None; Prepared=None; SurfaceListener=None
class KAMVault(App):
    def build(self):
        self.folder="/storage/emulated/0/Download"
        self.bg=os.path.join(self.folder,"kam_vault.png")
        self.pf=os.path.join(self.folder,"vault_photos")
        self.vf=os.path.join(self.folder,"vault_videos")
        self.tf=os.path.join(self.folder,"vault_thumbs")
        self.err=""; self.activity=None; self.keep=[]; self.native_views=[]
        self.mp=None; self.seek=None; self.play_pill=None; self.vid_ev=None; self.last_pos=0
        for d in [self.pf,self.vf,self.tf]:
            os.makedirs(d,exist_ok=True)
            open(os.path.join(d,".nomedia"),"a").close()
        self.root=FloatLayout(); self.home(); return self.root
    def run_ui(self,act,fn):
        r=Run(fn); self.keep.append(r); act.runOnUiThread(r)
    def stop_video(self):
        if self.vid_ev: self.vid_ev.cancel(); self.vid_ev=None
        if self.mp is not None:
            try: self.mp.stop(); self.mp.release()
            except Exception: pass
            self.mp=None
        if self.activity is not None and self.native_views:
            views=list(self.native_views); act=self.activity
            self.native_views=[]
            def remove():
                for view in views:
                    try: view.setVisibility(8)
                    except Exception: pass
                    try:
                        parent=view.getParent()
                        if parent: parent.removeView(view)
                    except Exception: pass
            try: self.run_ui(act,remove)
            except Exception: pass
            Clock.schedule_once(lambda dt:self.run_ui(act,remove),0.3)
    def play_native(self,path,err_label):
        try:
            from jnius import autoclass
            PythonActivity=autoclass("org.kivy.android.PythonActivity")
            act=PythonActivity.mActivity; self.activity=act
            TextureView=autoclass("android.view.TextureView")
            Surface=autoclass("android.view.Surface")
            MediaPlayer=autoclass("android.media.MediaPlayer")
            Matrix=autoclass("android.graphics.Matrix")
            View=autoclass("android.view.View")
            SeekBar=autoclass("android.widget.SeekBar")
            FrameLayout=autoclass("android.widget.FrameLayout")
            LayoutParams=autoclass("android.widget.FrameLayout$LayoutParams")
            ColorStateList=autoclass("android.content.res.ColorStateList")
            DARK=-1442840576
            def make_btn(fn):
                b=View(act)
                b.setBackgroundColor(0)
                c=Click(fn); self.keep.append(c); self.keep.append(b)
                b.setOnClickListener(c)
                return b
            def create():
                tv=TextureView(act); self.keep.append(tv); self.native_views.append(tv)
                act.addContentView(tv,LayoutParams(-1,-1))
                def on_surface(surface,w,h):
                    try:
                        mp=MediaPlayer(); self.mp=mp; self.keep.append(mp)
                        mp.setSurface(Surface(surface))
                        mp.setDataSource(path)
                        def on_prepared(player):
                            try:
                                vw=player.getVideoWidth(); vh=player.getVideoHeight()
                                if vw>0 and vh>0 and w>0 and h>0:
                                    scale=min(w/vw,h/vh)
                                    sx=(vw*scale)/w; sy=(vh*scale)/h
                                    m=Matrix(); m.setScale(sx,sy,w/2,h/2)
                                    tv.setTransform(m)
                                if self.seek is not None:
                                    self.seek.setMax(player.getDuration())
                                player.start()
                            except Exception as e:
                                err_label.text=str(e)[:120]
                        prep=Prepared(on_prepared); self.keep.append(prep)
                        mp.setOnPreparedListener(prep)
                        mp.prepareAsync()
                    except Exception as e:
                        err_label.text=str(e)[:120]
                listener=SurfaceListener(on_surface); self.keep.append(listener)
                tv.setSurfaceTextureListener(listener)
                try:
                    b=make_btn(lambda:self.vault(self.kind))
                    p=LayoutParams(200,140); p.gravity=51; p.setMargins(20,80,0,0)
                    act.addContentView(b,p); self.native_views.append(b)
                except Exception as e:
                    err_label.text=str(e)[:120]
                try:
                    bar=FrameLayout(act); self.keep.append(bar)
                    bar.setBackgroundColor(DARK)
                    bp=LayoutParams(-1,170); bp.gravity=80; bp.setMargins(25,0,560,320)
                    act.addContentView(bar,bp); self.native_views.append(bar)
                    seek=SeekBar(act); self.seek=seek; self.keep.append(seek)
                    white=ColorStateList.valueOf(-1); self.keep.append(white)
                    seek.setProgressTintList(white); seek.setThumbTintList(white)
                    seek.setProgressBackgroundTintList(ColorStateList.valueOf(-7829368))
                    sp=LayoutParams(-1,110); sp.gravity=17; sp.setMargins(30,0,30,0)
                    bar.addView(seek,sp)
                except Exception as e:
                    err_label.text=str(e)[:120]
                try:
                    b=make_btn(lambda:self.restore_many([path]))
                    p=LayoutParams(300,170); p.gravity=85; p.setMargins(0,0,230,320)
                    act.addContentView(b,p); self.native_views.append(b)
                except Exception as e:
                    err_label.text=str(e)[:120]
                try:
                    def toggle():
                        if self.mp is None: return
                        try:
                            if self.mp.isPlaying():
                                self.mp.pause()
                                if self.play_pill: self.play_pill.label.text=">"
                            else:
                                self.mp.start()
                                if self.play_pill: self.play_pill.label.text="II"
                        except Exception: pass
                    btn=make_btn(toggle)
                    pp=LayoutParams(180,170); pp.gravity=85; pp.setMargins(0,0,25,320)
                    act.addContentView(btn,pp); self.native_views.append(btn)
                except Exception as e:
                    err_label.text=str(e)[:120]
                def tick(dt):
                    if self.mp is not None and self.seek is not None:
                        try:
                            pos=self.mp.getCurrentPosition()
                            want=self.seek.getProgress()
                            if abs(want-pos)>3000 and abs(want-self.last_pos)>3000:
                                self.mp.seekTo(want); pos=want
                            else:
                                self.seek.setProgress(pos)
                            self.last_pos=pos
                        except Exception: pass
                self.vid_ev=Clock.schedule_interval(tick,0.5)
            self.run_ui(act,create)
        except Exception as e:
            err_label.text=str(e)[:120]
    def home(self):
        self.stop_video(); self.root.clear_widgets()
        if os.path.exists(self.bg):
            self.root.add_widget(Image(source=self.bg,size_hint=(1,1),allow_stretch=True,keep_ratio=False))
        for x,kind in [(0.09,"photos"),(0.53,"videos")]:
            b=Button(text="",size_hint=(0.39,0.075),pos_hint={"x":x,"y":0.105},background_normal="",background_down="",background_color=(0,0,0,0))
            b.bind(on_release=lambda btn,k=kind:self.vault(k)); self.root.add_widget(b)
    def thumb(self,path):
        name=hashlib.md5((path+str(os.path.getsize(path))).encode()).hexdigest()+".jpg"
        t=os.path.join(self.tf,name)
        if os.path.exists(t) and os.path.getsize(t)>0: return t
        try:
            from jnius import autoclass
            Retriever=autoclass("android.media.MediaMetadataRetriever")
            CompressFormat=autoclass("android.graphics.Bitmap$CompressFormat")
            FOS=autoclass("java.io.FileOutputStream")
            r=Retriever(); r.setDataSource(path)
            bmp=r.getFrameAtTime(1000000)
            if bmp is None: bmp=r.getFrameAtTime(0)
            r.release()
            if bmp is None: raise Exception("no bitmap")
            out=FOS(t)
            bmp.compress(CompressFormat.JPEG,80,out)
            out.flush(); out.close(); bmp.recycle()
            return t
        except Exception as e:
            self.err=str(e)[:80]
            return None
    def vid_text(self,p):
        try:
            d=time.strftime("%Y-%m-%d",time.localtime(os.path.getmtime(p)))
            return "VIDEO\n"+duration(p)+"\n"+d+"\n%.1f MB\n"%(os.path.getsize(p)/1024/1024)+self.err
        except Exception: return "VIDEO\n"+self.err
    def cell_w(self,cols=4):
        return int((Window.width-4*(cols-1))/cols)
    def make_cell(self,path,cols=4):
        w=self.cell_w(cols)
        cell=FloatLayout(size_hint=(None,None),size=(w,w))
        t=self.thumb(path) if self.kind=="videos" else path
        if t:
            img=Image(source=t,size_hint=(1,1),pos_hint={"x":0,"y":0},fit_mode="cover")
            cell.add_widget(img); cell.img=img
            txt=duration(path) if self.kind=="videos" else ""
            b=Button(text=txt,font_size=32,bold=True,halign="right",valign="bottom",size_hint=(1,1),pos_hint={"x":0,"y":0},background_normal="",background_down="",background_color=(0,0,0,0))
            b.text_size=(w-12,w-8)
        else:
            cell.img=None
            b=Button(text=self.vid_text(path),font_size=13,halign="center",size_hint=(1,1),pos_hint={"x":0,"y":0},background_normal="",background_down="",background_color=(0.2,0.2,0.2,1))
        cell.add_widget(b); return cell,b
    def black(self,w):
        v=Widget(size_hint=(None,None),size=(w,w))
        def draw(x,*a):
            x.canvas.clear()
            with x.canvas:
                Color(0,0,0,1); Rectangle(pos=x.pos,size=x.size)
        v.bind(pos=draw,size=draw); return v
    def grid(self,cells,cols=4):
        w=self.cell_w(cols)
        box=BoxLayout(orientation="vertical",spacing=4,size_hint_y=None)
        box.bind(minimum_height=box.setter("height"))
        with box.canvas.before:
            Color(0.55,0.15,0.95,1)
            rect=Rectangle(pos=box.pos,size=box.size)
        box.bind(pos=lambda v,x:setattr(rect,"pos",x),size=lambda v,x:setattr(rect,"size",x))
        for i in range(0,len(cells),cols):
            part=cells[i:i+cols]
            row=BoxLayout(orientation="horizontal",spacing=4,size_hint_y=None,height=w)
            for j in range(cols-len(part)): row.add_widget(self.black(w))
            for cell in reversed(part): row.add_widget(cell)
            box.add_widget(row)
        sc=ScrollView(size_hint=(1,1)); sc.add_widget(box); return sc
    def pill(self,text,pos,size,fn,font=30):
        box=FloatLayout(size_hint=(None,None),size=size,pos_hint=pos)
        bg=Widget(size_hint=(1,1),pos_hint={"x":0,"y":0})
        def draw(w,*a):
            w.canvas.clear()
            with w.canvas:
                Color(0.16,0.16,0.16,1); RoundedRectangle(pos=w.pos,size=w.size,radius=[45])
        bg.bind(pos=draw,size=draw); box.add_widget(bg)
        t=lab(text,font_size=font,size_hint=(1,1),pos_hint={"x":0,"y":0},halign="center",valign="middle")
        t.text_size=size; box.add_widget(t); box.label=t
        b=Button(text="",size_hint=(1,1),pos_hint={"x":0,"y":0},background_normal="",background_down="",background_color=(0,0,0,0))
        b.bind(on_release=lambda btn:fn()); box.add_widget(b)
        return box
    def header(self,title,count,back_fn,add_fn=None,add_text="إضافة الصور"):
        head=FloatLayout(size_hint_y=None,height=190)
        if add_fn:
            head.add_widget(self.pill(add_text,{"x":0.02,"top":0.92},(300,92),add_fn,32))
        head.add_widget(self.pill("خروج",{"x":0.02,"y":0.04},(190,80),back_fn,32))
        t=lab(title,font_size=44,size_hint=(0.42,0.55),pos_hint={"x":0.42,"y":0.45},halign="right",valign="bottom")
        t.text_size=(int(Window.width*0.42),104); head.add_widget(t)
        c=lab(count,font_size=20,color=(0.8,0.8,0.8,1),size_hint=(0.42,0.40),pos_hint={"x":0.42,"y":0.05},halign="right",valign="top")
        c.text_size=(int(Window.width*0.42),76); head.add_widget(c)
        circle=Widget(size_hint=(None,None),size=(104,104),pos_hint={"right":0.98,"top":0.95})
        def draw(w,*a):
            w.canvas.clear()
            with w.canvas:
                Color(0.16,0.16,0.16,1); Ellipse(pos=w.pos,size=w.size)
        circle.bind(pos=draw,size=draw); head.add_widget(circle)
        arrow=Button(text=">",font_name="Roboto",font_size=54,color=(1,1,1,1),size_hint=(None,None),size=(104,104),pos_hint={"right":0.98,"top":0.95},background_normal="",background_down="",background_color=(0,0,0,0))
        arrow.bind(on_release=lambda b:back_fn()); head.add_widget(arrow)
        return head
    def mark(self,cell):
        circ=Widget(size_hint=(None,None),size=(62,62),pos_hint={"right":0.96,"top":0.96})
        circ.selected=False
        def draw(w,*a):
            w.canvas.clear()
            with w.canvas:
                if w.selected:
                    Color(0.08,0.80,0.35,1); Ellipse(pos=w.pos,size=w.size)
                else:
                    Color(0,0,0,0.25); Ellipse(pos=w.pos,size=w.size)
                    Color(1,1,1,1); Line(circle=(w.center_x,w.center_y,29),width=3)
        circ.draw=draw; circ.bind(pos=draw,size=draw); cell.add_widget(circ)
        num=Label(text="",font_name="Roboto",font_size=32,bold=True,color=(0,0,0,1),size_hint=(None,None),size=(62,62),pos_hint={"right":0.96,"top":0.96},halign="center",valign="middle")
        num.text_size=(62,62); cell.add_widget(num)
        return circ,num
    def vault(self,kind,sel=None):
        self.stop_video()
        self.kind=kind; self.root.clear_widgets()
        folder=self.pf if kind=="photos" else self.vf
        files=[n for n in sorted(os.listdir(folder),reverse=True) if n!=".nomedia"]
        lay=BoxLayout(orientation="vertical",padding=0,spacing=6,size_hint=(1,1))
        title="الصور" if kind=="photos" else "الفيديوهات"
        count=str(len(files))+" "+("الصور" if kind=="photos" else "فيديو")
        add_text="إضافة الصور" if kind=="photos" else "إضافة الفيديوهات"
        lay.add_widget(self.header(title,count,self.home,self.choose,add_text))
        cells=[]; marks={}
        def refresh():
            for p,(circ,num,cell) in marks.items():
                circ.selected=p in sel
                num.text=str(sel.index(p)+1) if p in sel else ""
                if cell.img: cell.img.color=(1,1,1,0.45) if p in sel else (1,1,1,1)
                circ.draw(circ)
        for name in files:
            path=os.path.join(folder,name); cell,b=self.make_cell(path)
            if sel is not None:
                circ,num=self.mark(cell); marks[path]=(circ,num,cell)
                def tog(btn,p=path):
                    if p in sel: sel.remove(p)
                    else: sel.append(p)
                    refresh()
                b.bind(on_release=tog)
            else:
                state={"long":False,"ev":None}
                def press(btn,p=path,st=state):
                    st["long"]=False
                    def go(dt):
                        st["long"]=True; self.vault(self.kind,[p])
                    st["ev"]=Clock.schedule_once(go,0.6)
                def release(btn,p=path,st=state):
                    if st["ev"]: st["ev"].cancel()
                    if not st["long"]: self.view(p)
                b.bind(on_press=press,on_release=release)
            cells.append(cell)
        if not cells: lay.add_widget(lab("فارغ",font_size=26))
        else: lay.add_widget(self.grid(cells))
        if sel is not None:
            refresh()
            bottom=FloatLayout(size_hint_y=None,height=130)
            d=self.pill("حذف",{"x":0.02,"center_y":0.5},(220,92),lambda:self.delete_many(list(sel)),32)
            bottom.add_widget(d)
            r=self.pill("استرجاع للاستوديو",{"center_x":0.52,"center_y":0.5},(400,92),lambda:self.restore_many(list(sel)),28)
            bottom.add_widget(r)
            c=self.pill("إلغاء",{"right":0.98,"center_y":0.5},(200,92),lambda:self.vault(self.kind),32)
            bottom.add_widget(c)
            lay.add_widget(bottom)
        self.root.add_widget(lay)
    def delete_many(self,paths):
        for p in paths:
            try: os.remove(p)
            except Exception: pass
        self.vault(self.kind)
    def restore_many(self,paths):
        self.stop_video()
        dest="/storage/emulated/0/DCIM/Camera"; os.makedirs(dest,exist_ok=True)
        for p in paths:
            try: shutil.move(p,os.path.join(dest,os.path.basename(p)))
            except Exception: pass
        self.vault(self.kind)
    def find(self):
        exts=(".png",".jpg",".jpeg") if self.kind=="photos" else (".mp4",".mkv",".mov")
        roots=["/storage/emulated/0/DCIM","/storage/emulated/0/Pictures","/storage/emulated/0/Download","/storage/emulated/0/Android/media/com.whatsapp/WhatsApp/Media"]
        found=[]
        for root in roots:
            for dp,ds,fs in os.walk(root):
                if "vault_" in dp: continue
                for n in fs:
                    if n.lower().endswith(exts):
                        p=os.path.join(dp,n)
                        try: found.append((os.path.getmtime(p),p))
                        except Exception: pass
        found.sort(reverse=True)
        return [p for t,p in found[:90]]
    def picker_header(self):
        head=FloatLayout(size_hint_y=None,height=160)
        bg=Widget(size_hint=(1,1),pos_hint={"x":0,"y":0})
        def draw(w,*a):
            w.canvas.clear()
            with w.canvas:
                Color(0.10,0.11,0.13,1); Rectangle(pos=w.pos,size=w.size)
        bg.bind(pos=draw,size=draw); head.add_widget(bg)
        grip=Widget(size_hint=(None,None),size=(110,10),pos_hint={"center_x":0.5,"top":0.92})
        def draw2(w,*a):
            w.canvas.clear()
            with w.canvas:
                Color(0.45,0.45,0.45,1); RoundedRectangle(pos=w.pos,size=w.size,radius=[5])
        grip.bind(pos=draw2,size=draw2); head.add_widget(grip)
        t=lab("المستخدمة حديثاً",font_size=40,size_hint=(0.70,0.65),pos_hint={"x":0.15,"y":0},halign="center",valign="middle")
        t.text_size=(int(Window.width*0.70),104); head.add_widget(t)
        v=Label(text="v",font_name="Roboto",font_size=26,color=(1,1,1,1),size_hint=(None,None),size=(50,60),pos_hint={"x":0.20,"y":0.08})
        head.add_widget(v)
        x=Button(text="X",font_name="Roboto",font_size=42,color=(1,1,1,1),size_hint=(None,None),size=(100,100),pos_hint={"right":0.99,"y":0},background_normal="",background_down="",background_color=(0,0,0,0))
        x.bind(on_release=lambda b:self.vault(self.kind)); head.add_widget(x)
        return head
    def choose(self):
        files=self.find(); sel=[]; marks={}
        self.root.clear_widgets()
        box=BoxLayout(orientation="vertical",spacing=0,padding=0,size_hint=(1,1))
        box.add_widget(self.picker_header())
        cells=[]
        def refresh():
            for p,(circ,num,cell) in marks.items():
                circ.selected=p in sel
                num.text=str(sel.index(p)+1) if p in sel else ""
                if cell.img: cell.img.color=(1,1,1,0.45) if p in sel else (1,1,1,1)
                circ.draw(circ)
        for path in files:
            cell,b=self.make_cell(path,cols=3)
            circ,num=self.mark(cell); marks[path]=(circ,num,cell)
            def tog(btn,p=path):
                if p in sel: sel.remove(p)
                else: sel.append(p)
                refresh()
            b.bind(on_release=tog); cells.append(cell)
        box.add_widget(self.grid(cells,cols=3))
        bottom=FloatLayout(size_hint_y=None,height=120)
        def do():
            if sel: self.add_files(list(sel))
        h=self.pill("إخفاء",{"center_x":0.5,"center_y":0.5},(320,92),do,34)
        bottom.add_widget(h)
        box.add_widget(bottom); self.root.add_widget(box)
    def add_files(self,paths):
        folder=self.pf if self.kind=="photos" else self.vf
        for s in paths:
            try: shutil.move(s,os.path.join(folder,os.path.basename(s)))
            except Exception: pass
        self.vault(self.kind)
    def view(self,path):
        folder=self.pf if self.kind=="photos" else self.vf
        names=[n for n in sorted(os.listdir(folder),reverse=True) if n!=".nomedia"]
        paths=[os.path.join(folder,n) for n in names]
        idx=paths.index(path) if path in paths else 0
        self.root.clear_widgets()
        box=FloatLayout(size_hint=(1,1))
        if self.kind=="photos":
            car=Carousel(direction="right",loop=True,size_hint=(1,1),pos_hint={"x":0,"y":0})
            for p in paths:
                car.add_widget(Image(source=p,fit_mode="contain"))
            car.index=idx; box.add_widget(car)
            e=self.pill("خروج",{"right":0.98,"top":0.98},(190,88),lambda:self.vault(self.kind),32)
            box.add_widget(e)
            r=self.pill("إرجاع للاستوديو",{"x":0.02,"y":0.02},(340,92),lambda:self.restore_many([paths[car.index]]),30)
            box.add_widget(r)
            self.root.add_widget(box)
        else:
            err=Label(text="",font_size=22,color=(1,0.4,0.4,1),size_hint=(0.9,0.2),pos_hint={"center_x":0.5,"center_y":0.5},halign="center")
            err.text_size=(int(Window.width*0.9),300); box.add_widget(err)
            box.add_widget(self.pill("خروج",{"x":0.02,"top":0.96},(200,140),lambda:None,36))
            box.add_widget(self.pill("ارجاع",{"right":0.79,"y":0.13},(300,170),lambda:None,40))
            self.play_pill=self.pill("II",{"right":0.98,"y":0.13},(180,170),lambda:None,44)
            box.add_widget(self.play_pill)
            self.root.add_widget(box)
            Clock.schedule_once(lambda dt:self.play_native(path,err),0.5)
KAMVault().run()