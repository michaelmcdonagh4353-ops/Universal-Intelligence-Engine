"""Generate a playable Rust 3D project from an explicit, source-owned scene export."""
import argparse
import hashlib
import json
import math
import re
import tempfile
from pathlib import Path

CARGO = """[package]
name = "uie-reconstructed-game"
version = "0.1.0"
edition = "2021"

[dependencies]
macroquad = "=0.4.16"

[package.metadata.android]
package_name = "org.uie.reconstructedgame"
label = "Reconstructed Game"
build_targets = ["aarch64-linux-android"]

[package.metadata.android.sdk]
min_sdk_version = 26
target_sdk_version = 34

[package.metadata.android.activity_attributes]
"android:exported" = "true"
"""

CORE = r'''
pub type V = [f32; 3];
pub struct Block { pub p: V, pub size: V, pub color: [u8; 4] }
pub struct Pickup { pub p: V, pub points: u32 }
pub struct State { pub p: V, pub score: u32, pub taken: Vec<bool> }

pub fn new_state() -> State {
    State { p: SPAWN, score: 0, taken: vec![false; PICKUPS.len()] }
}
fn blocked(p: V) -> bool {
    BLOCKS.iter().any(|b| (0..3).all(|i| (p[i]-b.p[i]).abs() < b.size[i]*0.5+0.35))
}
pub fn step(s: &mut State, mut direction: V, dt: f32) {
    if !dt.is_finite() || !direction.iter().all(|x| x.is_finite()) { return; }
    let length = direction.iter().map(|x| x*x).sum::<f32>().sqrt().max(1.0);
    for d in &mut direction { *d /= length; }
    for i in 0..3 {
        let mut candidate = s.p;
        candidate[i] = (s.p[i]+direction[i]*SPEED*dt.clamp(0.0,0.05)).clamp(MIN[i],MAX[i]);
        if !blocked(candidate) { s.p = candidate; }
    }
    for (i, pickup) in PICKUPS.iter().enumerate() {
        if !s.taken[i] && (0..3).map(|j| (pickup.p[j]-s.p[j]).powi(2)).sum::<f32>() < 1.0 {
            s.taken[i] = true;
            s.score = s.score.saturating_add(pickup.points);
        }
    }
}
#[cfg(test)]
mod tests {
    use super::*;
    #[test] fn initial_state() {
        let s = new_state();
        assert_eq!(s.p, SPAWN);
        assert_eq!(s.score, 0);
        assert_eq!(s.taken.len(), PICKUPS.len());
        assert!(!blocked(s.p));
    }
    #[test] fn stationary_and_invalid_input() {
        let mut s = new_state();
        step(&mut s,[0.0;3],0.05);
        assert_eq!(s.p, SPAWN);
        step(&mut s,[f32::NAN,0.0,0.0],0.05);
        assert_eq!(s.p, SPAWN);
    }
    #[test] fn bounds_and_collisions() {
        let mut s = new_state();
        for _ in 0..200 { step(&mut s,[1.0,-1.0,1.0],0.05); }
        assert!((0..3).all(|i| s.p[i]>=MIN[i] && s.p[i]<=MAX[i]));
        assert!(!blocked(s.p));
    }
    #[test] fn collect_once() {
        if let Some(p) = PICKUPS.first() {
            let mut s = new_state(); s.p = p.p;
            step(&mut s,[0.0;3],0.0);
            assert!(s.taken[0]);
            let score=s.score;
            step(&mut s,[0.0;3],0.0);
            assert_eq!(s.score,score);
        }
    }
}
'''

MAIN = r'''
use macroquad::prelude::*;
mod world;
use world::*;

fn v(a: V) -> Vec3 { vec3(a[0],a[1],a[2]) }
fn controls() -> V {
    let mut d = [0.0;3];
    if is_key_down(KeyCode::A) { d[0] -= 1.0; }
    if is_key_down(KeyCode::D) { d[0] += 1.0; }
    if is_key_down(KeyCode::W) { d[2] -= 1.0; }
    if is_key_down(KeyCode::S) { d[2] += 1.0; }
    if is_key_down(KeyCode::Space) { d[1] += 1.0; }
    if is_key_down(KeyCode::LeftShift) { d[1] -= 1.0; }
    for t in touches() {
        if t.phase == TouchPhase::Ended || t.phase == TouchPhase::Cancelled { continue; }
        let x=t.position.x/screen_width();
        let y=t.position.y/screen_height();
        if y>0.65 {
            if x<0.16 { d[0]-=1.0; }
            else if x<0.32 { d[0]+=1.0; }
            else if x<0.48 { d[2]-=1.0; }
            else if x<0.64 { d[2]+=1.0; }
            else if x<0.82 { d[1]+=1.0; }
            else { d[1]-=1.0; }
        }
    }
    d
}
#[macroquad::main("UIE reconstructed game")]
async fn main() {
    let mut s=new_state();
    loop {
        if is_key_pressed(KeyCode::R) { s=new_state(); }
        step(&mut s,controls(),get_frame_time());
        clear_background(Color::from_rgba(117,161,200,255));
        let p=v(s.p);
        set_camera(&Camera3D {
            position:p+vec3(10.0,8.0,13.0),
            target:p, up:vec3(0.0,1.0,0.0),
            ..Default::default()
        });
        draw_grid(40,1.0,DARKGRAY,GRAY);
        for b in BLOCKS {
            let c=b.color;
            draw_cube(v(b.p),v(b.size),None,Color::from_rgba(c[0],c[1],c[2],c[3]));
        }
        for (i,pickup) in PICKUPS.iter().enumerate() {
            if !s.taken[i] { draw_sphere(v(pickup.p),0.4,None,YELLOW); }
        }
        draw_cube(p,vec3(0.7,1.1,0.7),None,BLUE);
        set_default_camera();
        draw_text(TITLE,20.0,40.0,36.0,WHITE);
        draw_text(&format!("Score {}  |  Altitude {:.1}",s.score,s.p[1]),20.0,70.0,24.0,WHITE);
        let labels=["LEFT","RIGHT","FWD","BACK","UP","DOWN"];
        for (i,label) in labels.iter().enumerate() {
            let edges=[0.0,0.16,0.32,0.48,0.64,0.82,1.0];
            let x=edges[i]*screen_width();
            let w=(edges[i+1]-edges[i])*screen_width();
            draw_rectangle(x,screen_height()*0.78,w-2.0,screen_height()*0.22,Color::from_rgba(20,30,45,130));
            draw_text(label,x+5.0,screen_height()*0.88,(w/5.0).min(24.0),WHITE);
        }
        next_frame().await;
    }
}
'''

def require(ok, message):
    if not ok:
        raise ValueError(message)

def number(x):
    require(type(x) in (int, float) and math.isfinite(x) and abs(x) <= 10000, "Invalid bounded number")
    return float(x)

def vec(x):
    require(isinstance(x, list) and len(x) == 3, "Expected 3-vector")
    return [number(v) for v in x]

def keys(d, fields):
    require(isinstance(d, dict) and set(d) == set(fields), "Expected exactly: " + ", ".join(fields))

def vector_code(v):
    return "[" + ",".join(repr(x)+"f32" for x in v) + "]"

def reconstruct(path, out):
    require(out is not None and not out.exists(), "Specify a new output directory")
    with path.open("rb") as f:
        raw=f.read(2**20+1)
    require(len(raw)<=2**20,"Scene export exceeds 1 MiB")
    d=json.loads(raw)
    keys(d, ["schema","title","spawn","bounds","speed","blocks","pickups"])
    require(type(d["schema"]) is int and d["schema"]==1,"Unsupported schema")
    title=d["title"]
    require(isinstance(title,str) and re.fullmatch(r"[A-Za-z0-9 _.-]{1,64}",title),"Use a simple title")
    spawn=vec(d["spawn"])
    keys(d["bounds"],["min","max"])
    lo,hi=vec(d["bounds"]["min"]),vec(d["bounds"]["max"])
    require(all(a<b and a<=s<=b for a,b,s in zip(lo,hi,spawn)),"Invalid bounds or spawn")
    speed=number(d["speed"])
    require(0<speed<=100,"Speed must be between 0 and 100")
    require(isinstance(d["blocks"],list) and len(d["blocks"])<=1000,"At most 1000 blocks")
    require(isinstance(d["pickups"],list) and len(d["pickups"])<=1000,"At most 1000 pickups")
    blocks=[]
    for b in d["blocks"]:
        keys(b,["position","size","rgba"])
        p,size=vec(b["position"]),vec(b["size"])
        require(all(x>0 for x in size),"Block size must be positive")
        color=b["rgba"]
        require(isinstance(color,list) and len(color)==4 and all(type(x) is int and 0<=x<=255 for x in color),"Invalid RGBA")
        blocks.append((p,size,color))
    require(not any(all(abs(spawn[i]-p[i]) < size[i]/2+0.35 for i in range(3)) for p,size,c in blocks),"Spawn intersects a block")
    pickups=[]
    for item in d["pickups"]:
        keys(item,["position","points"])
        p=vec(item["position"]); points=item["points"]
        require(all(a<=v<=b for a,v,b in zip(lo,p,hi)),"Pickup outside bounds")
        require(type(points) is int and 1<=points<=100000,"Invalid pickup points")
        pickups.append((p,points))
    data = [
        "pub const TITLE: &str = "+json.dumps(title)+";",
        "pub const SPAWN: V = "+vector_code(spawn)+";",
        "pub const MIN: V = "+vector_code(lo)+";",
        "pub const MAX: V = "+vector_code(hi)+";",
        "pub const SPEED: f32 = "+repr(speed)+"f32;",
        "pub static BLOCKS: &[Block] = &["]
    data += ["Block { p: "+vector_code(p)+",size: "+vector_code(s)+",color:"+json.dumps(c)+" }," for p,s,c in blocks]
    data += ["];","pub static PICKUPS: &[Pickup] = &["]
    data += ["Pickup { p: "+vector_code(p)+",points:"+str(n)+" }," for p,n in pickups]
    data += ["];"]
    files={"Cargo.toml":CARGO, "src/world.rs":CORE+"\n"+"\n".join(data)+"\n", "src/main.rs":MAIN,
           "scene.json":json.dumps(d,indent=2,allow_nan=False)+"\n"}
    out.mkdir(parents=False)
    (out/"src").mkdir()
    for name,content in files.items():
        with (out/name).open("x",encoding="utf-8") as f: f.write(content)
    return {"project":str(out),"blocks":len(blocks),"pickups":len(pickups),
            "files":{n:hashlib.sha256((out/n).read_bytes()).hexdigest() for n in files},
            "compiled":False,"source_equivalence_verified":False,
            "limitations":["Explicit JSON export only; no APK decompilation or automatic asset extraction.",
                           "Box geometry, flight, box collisions and score pickups only.",
                           "No original shaders, animation, networking or arbitrary gameplay scripts."]}

EXAMPLE={"schema":1,"title":"Demo Flight","spawn":[0,2,0],
         "bounds":{"min":[-20,1,-20],"max":[20,30,20]},"speed":8,
         "blocks":[{"position":[4,2,4],"size":[2,4,2],"rgba":[90,100,140,255]}],
         "pickups":[{"position":[0,3,-5],"points":10}]}

def self_test():
    with tempfile.TemporaryDirectory() as t:
        root=Path(t); p=root/"scene.json"; p.write_text(json.dumps(EXAMPLE))
        result=reconstruct(p,root/"one")
        assert result["blocks"]==1 and result["pickups"]==1
        assert result["files"]==reconstruct(p,root/"two")["files"]
        assert "Demo Flight" in (root/"one/src/world.rs").read_text()
        try: reconstruct(p,root/"one")
        except ValueError: pass
        else: raise AssertionError("Overwrite accepted")
        p.write_text(json.dumps(dict(EXAMPLE,title='bad"; code')))
        try: reconstruct(p,root/"three")
        except ValueError: pass
        else: raise AssertionError("Invalid title accepted")
        assert not (root/"three").exists()
    return {"passed":True,"scope":"generator only; Rust compilation not tested"}

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input",nargs="?",type=Path)
    parser.add_argument("--out",type=Path)
    parser.add_argument("--example",action="store_true")
    parser.add_argument("--test",action="store_true")
    args=parser.parse_args()
    try:
        print(json.dumps(EXAMPLE if args.example else self_test() if args.test else reconstruct(args.input,args.out),indent=2))
    except (ValueError,TypeError,AttributeError,OSError,OverflowError) as exc:
        parser.exit(1,str(exc)+"\n")
