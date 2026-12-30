(() => {
  const form = document.getElementById("roast-form");
  const usernameInput = document.getElementById("username-input");
  const clearInputBtn = document.getElementById("clear-input-btn");
  const roastBtn = document.getElementById("roast-btn");
  const btnContent = roastBtn.querySelector(".btn-content");
  const btnLoader = roastBtn.querySelector(".btn-loader");
  const intensityPills = document.querySelectorAll(".intensity-pill");
  const sampleChips = document.querySelectorAll(".sample-chip");

  const errorBanner = document.getElementById("error-banner");
  const errorMessage = document.getElementById("error-message");
  const dismissErrorBtn = document.getElementById("dismiss-error-btn");

  const loadingPanel = document.getElementById("loading-panel");
  const loadingStatus = document.getElementById("loading-status");

  const resultSection = document.getElementById("result-section");
  const roastCard = document.getElementById("roast-card");
  const cardIntensityBadge = document.getElementById("card-intensity-badge");
  const cardAvatar = document.getElementById("card-avatar");
  const cardDisplayName = document.getElementById("card-display-name");
  const cardUsernameLink = document.getElementById("card-username-link");
  const cardArchetype = document.getElementById("card-archetype");
  const cardBio = document.getElementById("card-bio");

  const statRepos = document.getElementById("stat-repos");
  const statFollowers = document.getElementById("stat-followers");
  const statStars = document.getElementById("stat-stars");
  const statLanguage = document.getElementById("stat-language");

  const cardHeadline = document.getElementById("card-headline");
  const cardRoast = document.getElementById("card-roast");
  const cardAuraTier = document.getElementById("card-aura-tier");
  const cardAuraScore = document.getElementById("card-aura-score");
  const auraProgressbar = document.getElementById("aura-progressbar");
  const auraFill = document.getElementById("aura-fill");
  const cardLanguagesList = document.getElementById("card-languages-list");

  const downloadBtn = document.getElementById("download-btn");
  const downloadBtnText = document.getElementById("download-btn-text");
  const copyBtn = document.getElementById("copy-btn");
  const roastAnotherBtn = document.getElementById("roast-another-btn");

  const toast = document.getElementById("toast");
  const toastMessage = document.getElementById("toast-message");

  const LOADING_MESSAGES = [
    "Scanning public repositories...",
    "Auditing abandoned side projects...",
    "Checking follower-to-following ratio...",
    "Summoning Gemini 2.5 Flash...",
    "Calculating Developer Aura Score...",
  ];

  let selectedIntensity = "spicy";
  let currentResult = null;
  let loadingTimer = null;
  let toastTimer = null;
  let auraAnimationFrame = null;

  function formatCompactNumber(value) {
    const num = Number(value) || 0;
    if (num >= 1_000_000) {
      return `${(num / 1_000_000).toFixed(1).replace(/\.0$/, "")}M`;
    }
    if (num >= 1_000) {
      return `${(num / 1_000).toFixed(1).replace(/\.0$/, "")}k`;
    }
    return String(num);
  }

  function getAuraTierLabel(score) {
    if (score >= 90) return "Mythic Open-Source Deity";
    if (score >= 75) return "Main-Branch Menace";
    if (score >= 55) return "Chaotic Shipper";
    if (score >= 35) return "Tutorial Survivor";
    return "Force-Push Hazard";
  }

  function showToast(message) {
    if (toastTimer) {
      clearTimeout(toastTimer);
    }
    toastMessage.textContent = message;
    toast.classList.remove("hidden");
    toastTimer = setTimeout(() => {
      toast.classList.add("hidden");
    }, 2600);
  }

  function showError(message) {
    errorMessage.textContent = message;
    errorBanner.classList.remove("hidden");
  }

  function clearError() {
    errorMessage.textContent = "";
    errorBanner.classList.add("hidden");
  }

  function setLoadingState(isLoading) {
    roastBtn.disabled = isLoading;
    usernameInput.disabled = isLoading;
    intensityPills.forEach((pill) => {
      pill.disabled = isLoading;
    });
    sampleChips.forEach((chip) => {
      chip.disabled = isLoading;
    });

    if (isLoading) {
      btnContent.classList.add("hidden");
      btnLoader.classList.remove("hidden");
      loadingPanel.classList.remove("hidden");
      resultSection.classList.add("hidden");

      let step = 0;
      loadingStatus.textContent = LOADING_MESSAGES[0];
      loadingTimer = setInterval(() => {
        step = (step + 1) % LOADING_MESSAGES.length;
        loadingStatus.textContent = LOADING_MESSAGES[step];
      }, 1500);
    } else {
      btnContent.classList.remove("hidden");
      btnLoader.classList.add("hidden");
      loadingPanel.classList.add("hidden");
      if (loadingTimer) {
        clearInterval(loadingTimer);
        loadingTimer = null;
      }
    }
  }

  function animateAuraScore(targetScore) {
    if (auraAnimationFrame) {
      cancelAnimationFrame(auraAnimationFrame);
      auraAnimationFrame = null;
    }

    const clamped = Math.max(1, Math.min(100, Number(targetScore) || 1));
    auraProgressbar.setAttribute("aria-valuenow", String(clamped));
    cardAuraTier.textContent = getAuraTierLabel(clamped);

    auraFill.style.transition = "none";
    auraFill.style.width = "0%";
    cardAuraScore.textContent = "0";

    // Force layout flush so the transition animates from 0% to the target width.
    void auraFill.offsetWidth;

    auraFill.style.transition = "width 1.1s cubic-bezier(0.22, 1, 0.36, 1)";
    auraFill.style.width = `${clamped}%`;

    const duration = 950;
    const startTime = performance.now();

    function stepCounter(now) {
      const elapsed = now - startTime;
      const progress = Math.min(1, elapsed / duration);
      const eased = 1 - Math.pow(1 - progress, 3);
      const currentValue = Math.max(1, Math.round(eased * clamped));
      cardAuraScore.textContent = String(currentValue);

      if (progress < 1) {
        auraAnimationFrame = requestAnimationFrame(stepCounter);
      } else {
        cardAuraScore.textContent = String(clamped);
        auraAnimationFrame = null;
      }
    }

    auraAnimationFrame = requestAnimationFrame(stepCounter);
  }

  function renderRoastCard(data) {
    const { github, roast } = data;
    currentResult = data;

    const intensity = (roast.intensity || selectedIntensity).toLowerCase();
    cardIntensityBadge.textContent = `${intensity.toUpperCase()} MODE`;
    cardIntensityBadge.className = `card-intensity-badge intensity-${intensity}`;

    cardAvatar.crossOrigin = "anonymous";
    cardAvatar.alt = `${github.username}'s GitHub avatar`;
    cardAvatar.src = github.avatar_url || "";

    cardDisplayName.textContent = github.display_name || github.username;
    cardUsernameLink.textContent = `@${github.username}`;
    cardUsernameLink.href = github.profile_url || `https://github.com/${github.username}`;
    cardArchetype.textContent = roast.archetype;

    if (github.bio) {
      cardBio.textContent = github.bio;
      cardBio.classList.remove("hidden");
    } else {
      cardBio.textContent = "";
      cardBio.classList.add("hidden");
    }

    statRepos.textContent = formatCompactNumber(github.public_repos);
    statRepos.title = `${github.public_repos} public repositories`;

    statFollowers.textContent = formatCompactNumber(github.followers);
    statFollowers.title = `${github.followers} followers`;

    statStars.textContent = formatCompactNumber(github.total_stars);
    statStars.title = `${github.total_stars} stars across latest 10 updated repos`;

    statLanguage.textContent = github.top_language || "None";
    statLanguage.title = github.top_language || "None";

    cardHeadline.textContent = roast.headline;
    cardRoast.textContent = roast.roast;

    cardLanguagesList.innerHTML = "";
    const langs = Array.isArray(github.top_languages) ? github.top_languages.slice(0, 4) : [];
    if (langs.length > 0) {
      langs.forEach((lang) => {
        const tag = document.createElement("span");
        tag.className = "lang-tag";
        tag.textContent = lang;
        cardLanguagesList.appendChild(tag);
      });
    } else {
      const tag = document.createElement("span");
      tag.className = "lang-tag";
      tag.textContent = "No Languages Detected";
      cardLanguagesList.appendChild(tag);
    }

    resultSection.classList.remove("hidden");
    animateAuraScore(roast.aura_score);
    resultSection.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }

  async function submitRoast(event) {
    event.preventDefault();
    clearError();

    const cleanedUsername = usernameInput.value.trim().replace(/^@+/, "");
    usernameInput.value = cleanedUsername;
    clearInputBtn.classList.toggle("hidden", cleanedUsername.length === 0);

    if (!cleanedUsername) {
      showError("Please enter a GitHub username to roast.");
      usernameInput.focus();
      return;
    }

    setLoadingState(true);

    try {
      const response = await fetch("/api/roast", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          username: cleanedUsername,
          intensity: selectedIntensity,
        }),
      });

      const data = await response.json().catch(() => ({}));
      if (!response.ok) {
        throw new Error(data.error || `Request failed with status ${response.status}.`);
      }

      if (!data.github || !data.roast) {
        throw new Error("Received an unexpected response from the server.");
      }

      renderRoastCard(data);
    } catch (err) {
      showError(err.message || "Something went wrong while generating your roast.");
    } finally {
      setLoadingState(false);
    }
  }

  async function handleDownloadPng() {
    if (!currentResult) return;
    if (typeof window.html2canvas !== "function") {
      showError("PNG export library failed to load. Check your connection and refresh.");
      return;
    }

    downloadBtn.disabled = true;
    downloadBtnText.textContent = "Rendering PNG...";
    roastCard.classList.add("is-exporting");

    try {
      if (document.fonts && document.fonts.ready) {
        await document.fonts.ready;
      }

      if (cardAvatar.src && !cardAvatar.complete) {
        await Promise.race([
          new Promise((resolve) => {
            cardAvatar.addEventListener("load", resolve, { once: true });
            cardAvatar.addEventListener("error", resolve, { once: true });
          }),
          new Promise((resolve) => setTimeout(resolve, 3000)),
        ]);
      }

      // Ensure final Aura Score state is painted before snapshot.
      const finalScore = Math.max(1, Math.min(100, Number(currentResult.roast.aura_score) || 1));
      auraFill.style.width = `${finalScore}%`;
      cardAuraScore.textContent = String(finalScore);

      const canvas = await window.html2canvas(roastCard, {
        useCORS: true,
        allowTaint: false,
        backgroundColor: "#0C0C0C",
        scale: 2,
        logging: false,
      });

      const link = document.createElement("a");
      const safeUser = (currentResult.github.username || "developer")
        .toLowerCase()
        .replace(/[^a-z0-9_-]/g, "");
      link.download = `${safeUser || "developer"}-roast.png`;
      link.href = canvas.toDataURL("image/png");
      document.body.appendChild(link);
      link.click();
      document.body.removeChild(link);

      showToast("PNG card downloaded!");
    } catch (err) {
      showError("Could not capture PNG card. Please try again.");
    } finally {
      roastCard.classList.remove("is-exporting");
      downloadBtn.disabled = false;
      downloadBtnText.textContent = "Download PNG Card";
    }
  }

  async function handleCopyRoast() {
    if (!currentResult) return;

    const { github, roast } = currentResult;
    const textToCopy = [
      `${roast.headline}`,
      `@${github.username} • ${roast.archetype} • Aura Score: ${roast.aura_score}/100`,
      "",
      roast.roast,
    ].join("\n");

    try {
      if (navigator.clipboard && navigator.clipboard.writeText) {
        await navigator.clipboard.writeText(textToCopy);
      } else {
        const tempArea = document.createElement("textarea");
        tempArea.value = textToCopy;
        tempArea.style.position = "fixed";
        tempArea.style.opacity = "0";
        document.body.appendChild(tempArea);
        tempArea.focus();
        tempArea.select();
        document.execCommand("copy");
        document.body.removeChild(tempArea);
      }
      showToast("Copied!");
    } catch (err) {
      showError("Unable to copy to clipboard in this browser.");
    }
  }

  intensityPills.forEach((pill) => {
    pill.addEventListener("click", () => {
      selectedIntensity = pill.dataset.intensity || "spicy";
      intensityPills.forEach((item) => {
        const isSelected = item === pill;
        item.classList.toggle("active", isSelected);
        item.setAttribute("aria-checked", String(isSelected));
      });
    });
  });

  sampleChips.forEach((chip) => {
    chip.addEventListener("click", () => {
      const sample = chip.dataset.sample || "";
      usernameInput.value = sample;
      clearInputBtn.classList.toggle("hidden", sample.length === 0);
      clearError();
      usernameInput.focus();
    });
  });

  usernameInput.addEventListener("input", () => {
    clearInputBtn.classList.toggle("hidden", usernameInput.value.trim().length === 0);
    if (!errorBanner.classList.contains("hidden")) {
      clearError();
    }
  });

  clearInputBtn.addEventListener("click", () => {
    usernameInput.value = "";
    clearInputBtn.classList.add("hidden");
    usernameInput.focus();
  });

  dismissErrorBtn.addEventListener("click", clearError);
  form.addEventListener("submit", submitRoast);
  downloadBtn.addEventListener("click", handleDownloadPng);
  copyBtn.addEventListener("click", handleCopyRoast);
  roastAnotherBtn.addEventListener("click", () => {
    usernameInput.focus();
    usernameInput.select();
    window.scrollTo({ top: 0, behavior: "smooth" });
  });
})();
