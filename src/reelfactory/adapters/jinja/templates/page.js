(function () {
  "use strict";
  document.documentElement.classList.add("js");

  // Without script every panel shows one under the other, so the tab roles are added here.
  const list = document.querySelector(".tabs");
  const tabs = Array.from(list.querySelectorAll("a"));
  const panels = Array.from(document.querySelectorAll("main > section"));
  list.setAttribute("role", "tablist");
  tabs.forEach((tab, position) => {
    tab.setAttribute("role", "tab");
    tab.setAttribute("aria-controls", panels[position].id);
    panels[position].setAttribute("role", "tabpanel");
    panels[position].setAttribute("aria-labelledby", tab.id);
    panels[position].tabIndex = 0;
  });

  // The address says where to be: `#tab-<name>` a tab, `#card-<n>` a scene's card (in the
  // Storyboard tab), and `#tab-overview&t=<seconds>` the player at that second (Play from here).
  function placeOf(hash) {
    const [name, ...rest] = hash.split("&");
    const given = new URLSearchParams(rest.join("&")).get("t");
    const seconds = given === null || given.trim() === "" ? NaN : Number(given);
    return { name: name, start: Number.isFinite(seconds) ? seconds : null };
  }

  function indexOfTab(name) {
    return tabs.findIndex((tab) => tab.getAttribute("href") === name);
  }

  function select(index, moveFocus) {
    tabs.forEach((tab, position) => {
      const chosen = position === index;
      tab.setAttribute("aria-selected", chosen ? "true" : "false");
      tab.tabIndex = chosen ? 0 : -1;
      panels[position].hidden = !chosen;
    });
    if (index !== indexOfTab("#tab-overview")) {
      pausePlayer();
    }
    if (moveFocus) {
      tabs[index].focus();
    }
  }

  // The tabs sit in the fixed top block, so a chosen tab shows from its start at the window's top.
  function choose(index, moveFocus) {
    select(index, moveFocus);
    window.scrollTo(0, 0);
  }

  // A card link stops just below the fixed block, whose height changes when the steps line wraps.
  const top = document.querySelector("header.top");
  function measureTop() {
    document.documentElement.style.setProperty("--top-height", top.offsetHeight + "px");
  }
  measureTop();
  window.addEventListener("resize", measureTop);

  // A player in a hidden panel must not keep playing its sound.
  function pausePlayer() {
    const player = document.querySelector("#tab-overview video");
    if (player !== null) {
      player.pause();
    }
  }

  function startPlayerAt(seconds) {
    const player = document.querySelector("#tab-overview video");
    if (player === null) {
      return;
    }
    const start = () => {
      player.currentTime = seconds;
      const playing = player.play();
      if (playing !== undefined) {
        // A browser may want a click before it plays; the player is then ready at the scene.
        playing.catch(() => {});
      }
    };
    if (player.readyState > 0) {
      start();
    } else {
      player.addEventListener("loadedmetadata", start, { once: true });
    }
  }

  function show(hash) {
    const place = placeOf(hash);
    const tabIndex = indexOfTab(place.name);
    if (tabIndex !== -1) {
      choose(tabIndex, false);
      if (place.start !== null && place.name === "#tab-overview") {
        startPlayerAt(place.start);
      }
      return;
    }
    const card = place.name.startsWith("#card-") ? document.getElementById(place.name.slice(1)) : null;
    if (card === null) {
      select(0, false);
      return;
    }
    select(indexOfTab("#tab-storyboard"), false);
    measureTop();
    card.scrollIntoView();
  }

  tabs.forEach((tab, index) => {
    tab.addEventListener("click", (event) => {
      event.preventDefault();
      choose(index, false);
      history.replaceState(null, "", tab.getAttribute("href"));
    });
    tab.addEventListener("keydown", (event) => {
      if (event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) {
        return;
      }
      const last = tabs.length - 1;
      const moves = {
        ArrowRight: index === last ? 0 : index + 1,
        ArrowLeft: index === 0 ? last : index - 1,
        Home: 0,
        End: last,
      };
      if (!(event.key in moves)) {
        return;
      }
      event.preventDefault();
      choose(moves[event.key], true);
      history.replaceState(null, "", tabs[moves[event.key]].getAttribute("href"));
    });
  });
  window.addEventListener("hashchange", () => show(window.location.hash));
  const firstHash = window.location.hash;
  show(firstHash);
  // The browser goes to an address's element itself once the page has loaded, which would put a
  // tab's panel under the fixed block. The page is put right again once, but only if the person
  // has not since chosen a tab, followed a link or scrolled.
  let personActed = false;
  ["wheel", "touchstart", "keydown", "mousedown"].forEach((name) => {
    window.addEventListener(name, () => { personActed = true; }, { once: true, passive: true });
  });
  window.addEventListener("load", () => {
    if (!personActed && window.location.hash === firstHash) {
      show(firstHash);
    }
  }, { once: true });

  // Play from here is a link. Before it goes, the history is set to this card, so Back returns to it.
  document.querySelectorAll(".jump").forEach((link) => {
    link.addEventListener("click", () => {
      history.replaceState(null, "", "#" + link.closest(".card").id);
    });
  });

  document.querySelectorAll(".copy").forEach((button) => {
    button.addEventListener("click", () => {
      const command = button.dataset.command;
      navigator.clipboard.writeText(command).then(
        () => { button.textContent = "Copied"; },
        () => { button.textContent = "Not copied: select the command"; }
      );
    });
  });
})();
