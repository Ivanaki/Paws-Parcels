// Sample actual draw intervals, including frames skipped by the Player.
window.transitions = [];
document.addEventListener("DOMContentLoaded", () => {
    const video = document.querySelector("#loading-video");
    if (!video) return;
    new MutationObserver(() => transitions.push(video.hidden))
        .observe(video, {attributes:true, attributeFilter:["hidden"]});
});
let gl, timer, query, previous, pending = [], frames = [], gpu = [], formats = {};
// Columns: interval, draws, draws with multiple instances, triangles, framebuffer binds, 3/6-index draws.
let calls = 0, instanced = 0, triangles = 0, targets = 0, full = 0;
const detailed = location.search.includes("passes");
let viewport = "", bucket = "", passes = [], sequence = 0;
function endQuery() {
    if (!query) return;
    gl.endQuery(timer.TIME_ELAPSED_EXT);
    pending.push({query, bucket});
    query = null;
}
const proto = WebGL2RenderingContext.prototype;
function hook(name, before) {
    const original = proto[name];
    proto[name] = function(...args) {
        before(this, args);
        return original.apply(this, args);
    };
}
hook("viewport", (_, a) => { viewport = a.slice(2).join("x"); });
hook("bindFramebuffer", () => {
    targets++;
    if (detailed) endQuery();
});
for (const name of ["drawElements", "drawArrays", "drawElementsInstanced", "drawArraysInstanced"]) {
    hook(name, (ctx, args) => {
        if (ctx.canvas.id !== "game") return;
        if (!gl) {
            gl = ctx;
            timer = gl.getExtension("EXT_disjoint_timer_query_webgl2");
        }
        if (!query && timer && frames.length % 8 === 0 && pending.length < 100) {
            bucket = detailed ? ++sequence + "/" + viewport : "frame";
            query = gl.createQuery();
            gl.beginQuery(timer.TIME_ELAPSED_EXT, query);
        }
        calls++;
        const count = args[name.includes("Elements") ? 1 : 2];
        const instances = name.endsWith("Instanced") ? args.at(-1) : 1;
        if (instances > 1) instanced++;
        if (args[0] === ctx.TRIANGLES) triangles += count * instances / 3;
        if (count === 3 || count === 6) full++;
    });
}

for (const name of ["texStorage2D","compressedTexImage2D","texImage2D"]) {
    hook(name, (_, args) => {
        const key = name + "/" + args[2];
        formats[key] = (formats[key] || 0) + 1;
    });
}
function frame(time) {
    endQuery();
    sequence = 0;
    if (pending.length && gl.getParameter(timer.GPU_DISJOINT_EXT)) {
        pending.forEach(q => gl.deleteQuery(q.query));
        pending = [];
    }
    while (pending.length && gl.getQueryParameter(pending[0].query, gl.QUERY_RESULT_AVAILABLE)) {
        const {query:q, bucket:key} = pending.shift();
        const ms = gl.getQueryParameter(q, gl.QUERY_RESULT) / 1e6;
        if (detailed) passes.push([key,ms]);
        else gpu.push(ms);
        gl.deleteQuery(q);
    }
    if (calls) {
        if (previous !== undefined) frames.push([time-previous, calls, instanced, triangles, targets, full]);
        previous = time;
    }
    calls = instanced = triangles = targets = full = 0;
    requestAnimationFrame(frame);
}
requestAnimationFrame(frame);
window.resetProfile = () => {
    endQuery();
    passes = [];
    frames = [];
    gpu = [];
    previous = undefined;
    pending.forEach(q => gl.deleteQuery(q.query));
    pending = [];
};
window.readProfile = () => ({
    frames, gpu, passes, formats, size:[gl.drawingBufferWidth,gl.drawingBufferHeight],
    renderer: gl.getExtension("WEBGL_debug_renderer_info")
        ? gl.getParameter(gl.getExtension("WEBGL_debug_renderer_info").UNMASKED_RENDERER_WEBGL)
        : gl.getParameter(gl.RENDERER),
    video: Array.from(document.querySelectorAll("video"), v => [v.paused,v.readyState,v.videoWidth,v.currentTime])
});
