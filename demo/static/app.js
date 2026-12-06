// Verilog Copilot demo: status polling and a copy button (live demo L5; UI redesign R1; demo v1 §8.4).
// Only the job view (/jobs/<job_id>) has an active job region, so only it polls: Describe never
// reloads, and a typed draft is never thrown away. It reads /api/status (a GET with no side effects)
// and writes text with textContent only; never innerHTML. When the job ends, or another job replaces
// it, the job view's own URL loads again (also a plain GET): the server then redirects to the result,
// shows what needs attention, or says the job is no longer tracked. Without JavaScript the
// "Refresh status" link does the same, and candidate code can still be selected or downloaded.
(function () {
  "use strict";

  // Copy buttons for server-rendered candidate code: built with createElement, copying textContent only.
  Array.prototype.forEach.call(document.querySelectorAll("pre[data-copy]"), function (pre) {
    var head = pre.previousElementSibling;
    if (!head || !head.classList.contains("code-head") || !navigator.clipboard) { return; }
    var tools = document.createElement("span");
    tools.className = "code-tools";
    var note = document.createElement("span");
    note.className = "copy-status";
    note.setAttribute("role", "status");
    var button = document.createElement("button");
    button.type = "button";
    button.className = "secondary small button-link";
    button.textContent = "Copy code";
    button.addEventListener("click", function () {
      navigator.clipboard.writeText(pre.textContent).then(function () {
        note.textContent = "Copied";
      }, function () {
        note.textContent = "Copy failed; select the code instead";
      });
      window.setTimeout(function () { note.textContent = ""; }, 4000);
    });
    tools.appendChild(note);
    tools.appendChild(button);
    while (head.lastElementChild && head.lastElementChild.tagName === "A") {
      tools.appendChild(head.lastElementChild);  // keep the download link beside the copy button
    }
    head.appendChild(tools);
  });

  var region = document.getElementById("job-status");
  if (!region || region.getAttribute("data-active") !== "true") { return; }
  var elapsed = document.getElementById("job-elapsed");
  var state = document.getElementById("job-state");
  var steps = document.getElementById("job-steps");
  var output = document.getElementById("job-output");
  var STAGES = [
    ["request.json", "request prepared"],
    ["response.json", "model response stored"],
    ["candidate.json", "candidate extracted and checked"],
    ["isolated_verification.json", "isolated compile and simulation recorded"],
    ["verification", "compile and simulation recorded"]
  ];

  function text(el, value) { if (el) { el.textContent = value; } }

  function renderSteps(progress) {
    if (!steps || !progress) { return; }
    while (steps.firstChild) { steps.removeChild(steps.firstChild); }
    (progress.attempts || []).forEach(function (attempt) {
      var done = STAGES.filter(function (s) { return attempt.files.indexOf(s[0]) >= 0; })
        .map(function (s) { return s[1]; });
      var li = document.createElement("li");
      var name = document.createElement("span");
      name.textContent = "Attempt " + attempt.index + (attempt.index === 0 ? " (initial)" : " (repair)");
      var what = document.createElement("span");
      what.className = "muted";
      what.textContent = done.length ? done[done.length - 1] : "starting";
      li.appendChild(name);
      li.appendChild(what);
      steps.appendChild(li);
    });
    if (progress.result) {
      var last = document.createElement("li");
      last.textContent = "Result published; inspecting stored evidence";
      steps.appendChild(last);
    }
  }

  function poll() {
    var request = new XMLHttpRequest();
    request.open("GET", "/api/status");
    request.setRequestHeader("Accept", "application/json");
    request.onload = function () {
      if (request.status !== 200) { schedule(4000); return; }
      var data;
      try { data = JSON.parse(request.responseText); } catch (e) { schedule(4000); return; }
      var job = data.job;
      if (!job || job.state === "finished" || job.job_id !== region.getAttribute("data-job")) {
        window.location.assign(window.location.pathname);  // this job's view, without any query
        return;
      }
      text(state, job.state === "cancelling" ? "Cancelling…" : "Running");
      text(elapsed, job.elapsed_s.toFixed(0) + " s");
      renderSteps(data.progress);
      text(output, data.output || "(no command output yet)");
      schedule(1500);
    };
    request.onerror = function () { schedule(4000); };
    request.send();
  }

  function schedule(ms) { window.setTimeout(poll, ms); }
  schedule(1000);
}());
