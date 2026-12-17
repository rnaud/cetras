"""Extract the reviewed web scripts once. No web checkout or Node needed to build."""
import json
from pathlib import Path
import subprocess
import sys

REV = "776f0cd2b5bbc4290eb2ec95756ad4e992d2e59a"
IDS = ["montmartre", "metro", "seine", "roofs", "rail", "sewers", "champ"]


def source(repo, name):
    return subprocess.check_output(
        ["git", "--no-replace-objects", "-C", repo, "show", f"{REV}:js/{name}.js"],
        text=True,
    )


def extract(repo):
    # Use only the data declarations and spawn builder from this exact revision.
    missions = source(repo, "missions")
    missions = missions[missions.index("export const MISSIONS"):missions.index("export function spawn(s)")]
    districts = source(repo, "districts")
    districts = districts[districts.index("function district("):]
    assert "W = 480," in source(repo, "world")
    script = """
const W = 480, G = {}, makeProp = () => null;
""" + districts + missions + """
console.log(JSON.stringify(MISSIONS.map((m,i) => {
    buildMission(i);
    return {title:m.sub, end:m.end, boss:m.boss || m.final, props:m.props,
            events:G.spawns.map((e,j) => ({id:j+1,...e}))};
})));
"""
    districts = json.loads(subprocess.check_output(
        ["node", "--input-type=module"], text=True, input=script
    ))
    if len(districts) != len(IDS):
        raise ValueError("unexpected district count")
    data = dict(version=1, revision=REV, camera_width=480, districts=dict(zip(IDS, districts)))
    return json.dumps(data, ensure_ascii=False, indent=2)


def reinforcements(repo):
    """Probe the actual truck and outpost updates in the reviewed revision."""
    data = json.loads(extract(repo))
    world = source(repo, "world")
    tactics = source(repo, "tactics")
    missions = source(repo, "missions")
    enemies = source(repo, "enemies")
    # No imports or game loop. Simulate spawn decisions with a fixed player,
    # a stationary camera and no damage. Ignore sound, dust and random idle offsets.
    script = "\n".join([
        next(line for line in world.splitlines() if line.startswith("export const W =")),
        next(line for line in world.splitlines() if line.startswith("export const onScreen =")),
        tactics[tactics.index("export const styles="):tactics.index("export const style=")],
        tactics[tactics.index("const positions="):tactics.index("export function drawPost")],
        missions[missions.index("export function spawn(s)"):missions.index("// scenery:")],
        "const TYPES = {};",
        enemies[enemies.index("TYPES.truck ="):enemies.index("// ---------- bosses")],
        "const districts = " + json.dumps(data["districts"]) + ";",
        """
const G={state:'play',cam:{},props:[]}, nearestPlayer=()=>G.player;
const noop=()=>{}, sfx={alert:noop,land:noop,engine:noop}, smoke=noop, popup=noop, rnd=()=>0;
function truck(event) {
    G.ents=[];
    G.cam.x=event.at;
    spawn(event);
    const e=G.ents[0], start=e.x, arrivals=[];
    let stopped;
    for(G.frame=1;G.frame<=360;G.frame++){
        TYPES.truck.update(e);
        if(!stopped && e.st==='unload') stopped=G.frame;
        if(G.ents.length>1){
            const p=G.ents.pop();
            arrivals.push({update:G.frame,age:e.t,offset:Math.round(p.x-e.x),
                           targetOffset:Math.round(p.targetX-e.x),nade:p.nade});
        }
    }
    if(!stopped || arrivals.length!==event.troops) throw Error('incomplete truck probe');
    return {event:event.id,at:event.at,start,stop:e.stopX,stopUpdate:stopped,arrivals};
}
function post(difficulty, distance, run=0) {
    G.run=run; G.difficulty=difficulty; G.props=[]; G.ents=[];
    const s={}; preparePost(s);
    if(!s.post) return null;
    G.cam.x=s.post.x-240;
    G.player={x:s.post.x-distance};
    const arrivals=[];
    for(G.frame=1;G.frame<=150;G.frame++){
        reinforcements(s,spawn);
        if(G.ents.length){
            const p=G.ents.pop();
            arrivals.push({age:s.post.age,perch:!!p.perch,targetOffset:(p.targetX??p.x)-p.x,nade:p.nade});
        }
    }
    return {x:s.post.x,top:s.post.top,arrivals};
}
const results={};
for(const [id,d] of Object.entries(districts)) {
    G.mi=Object.keys(results).length;
    const triggers={}, {x,top}=post(0,200);
    for(const [i,style] of styles.entries()){
        triggers[style.name]=post(i,200).arrivals;
        if(post(i,75).arrivals.length || post(i,329).arrivals.length || post(i,200,2))
            throw Error('outpost exclusions changed');
    }
    results[id]={trucks:d.events.filter(e=>e.type==='truck').map(truck),outpost:{x,top,triggers}};
}
console.log(JSON.stringify(results));
""",
    ])
    rows = json.loads(subprocess.check_output(
        ["node", "--input-type=module"], text=True, input=script
    ))
    return json.dumps(dict(version=1, revision=REV, districts=rows), ensure_ascii=False, indent=2)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("repo", type=Path)
    parser.add_argument("--reinforcements", action="store_true")
    args = parser.parse_args()
    print((reinforcements if args.reinforcements else extract)(args.repo))
