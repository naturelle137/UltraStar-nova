// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
// Song wishes page: search as you type, "Auf die Liste". No framework, no outside address.
(function () {
  "use strict";
  var token = new URLSearchParams(location.search).get("k") || "";
  var $ = function (id) { return document.getElementById(id); };
  var q = $("q"), nameField = $("name"), list = $("results"), status = $("status");
  var timer = null, seq = 0, generation = 0;

  try { nameField.value = localStorage.getItem("usn-wish-name") || ""; } catch (e) {}

  function say(text, kind) { status.textContent = text; status.className = kind || ""; }

  function api(path, params, init) {
    var qs = new URLSearchParams(params || {});
    qs.set("k", token);
    return fetch(path + "?" + qs.toString(), init || {}).then(function (r) {
      return r.json().then(function (j) { return { status: r.status, body: j }; });
    });
  }

  function row(song) {
    var li = document.createElement("li");
    var cover = document.createElement("div");
    cover.className = "cover";
    if (song.c) {
      cover.style.backgroundImage = "url('/api/cover?k=" + encodeURIComponent(token) + "&g=" + generation + "&i=" + song.i + "')";
    }
    var text = document.createElement("div");
    text.className = "text";
    var title = document.createElement("div");
    title.className = "title";
    title.textContent = song.t;
    var artist = document.createElement("div");
    artist.className = "artist";
    artist.textContent = song.a;
    text.appendChild(title);
    text.appendChild(artist);
    var button = document.createElement("button");
    button.type = "button";
    button.textContent = "Auf die Liste";
    button.addEventListener("click", function () { wish(song, button); });
    li.appendChild(cover);
    li.appendChild(text);
    li.appendChild(button);
    return li;
  }

  function search() {
    var text = q.value.trim();
    var mine = ++seq;
    if (text === "") { list.textContent = ""; say(""); return; }
    api("/api/search", { q: text }).then(function (r) {
      if (mine !== seq) { return; }
      if (r.status === 429) { say("Einen Moment bitte …", "bad"); return; }
      if (r.status !== 200) { say("Die Suche geht gerade nicht.", "bad"); return; }
      generation = r.body.g;
      list.textContent = "";
      r.body.songs.forEach(function (s) { list.appendChild(row(s)); });
      if (!r.body.ready) { say("Die Songliste wird geladen …"); }
      else if (r.body.total === 0) { say("Nichts gefunden."); }
      else if (r.body.total > r.body.songs.length) { say(r.body.total + " Treffer, weiter tippen zum Eingrenzen."); }
      else { say(""); }
    }).catch(function () { say("Keine Verbindung zum Fernseher.", "bad"); });
  }

  function wish(song, button) {
    var name = nameField.value.trim();
    try { localStorage.setItem("usn-wish-name", name); } catch (e) {}
    button.disabled = true;
    api("/api/add", {}, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ i: song.i, g: generation, name: name })
    }).then(function (r) {
      if (r.status === 200) {
        say(r.body.dup ? "Der Song steht schon auf der Liste." : "„" + song.t + "“ steht auf der Liste.", "ok");
        button.textContent = "Auf der Liste";
      } else if (r.status === 409) {
        say("Die Songliste hat sich geändert. Suche noch einmal.", "bad");
        button.disabled = false;
        search();
      } else if (r.status === 429) {
        say(r.body.error === "full" ? "Die Liste ist voll." : "Nicht so schnell, einen Moment bitte.", "bad");
        button.disabled = false;
      } else {
        say("Das hat nicht geklappt.", "bad");
        button.disabled = false;
      }
    }).catch(function () { say("Keine Verbindung zum Fernseher.", "bad"); button.disabled = false; });
  }

  q.addEventListener("input", function () { clearTimeout(timer); timer = setTimeout(search, 200); });
  q.focus();
})();
