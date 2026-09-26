(async () => {
  /********************************************************************
   * INSTAGRAM REEL EXTRACTOR
   *
   * RESULT:
   *   1. Detect active/visible reel
   *   2. Rewind to 0
   *   3. Capture VIDEO + AUDIO together
   *   4. Record complete reel
   *   5. Automatically download ONE MERGED FILE
   *   6. Also inspect network and expose raw CDN candidates
   *
   * Globals after completion:
   *
   *   __IG_MERGED_BLOB__
   *   __IG_MERGED_URL__
   *   __IG_MERGED_RESULT__
   *   __IG_RAW_STREAMS__
   *
   ********************************************************************/

  if (window.__IG_V3_RUNNING__) {
    console.warn("IG Reel Extractor is already running.");
    return;
  }

  window.__IG_V3_RUNNING__ = true;

  const sleep = ms =>
    new Promise(resolve => setTimeout(resolve, ms));

  const GREEN =
    "font-size:18px;font-weight:bold;color:#00c853";

  const BLUE =
    "font-weight:bold;color:#2979ff";

  const ORANGE =
    "font-weight:bold;color:#ff9800";

  const RED =
    "font-weight:bold;color:#f44336";

  console.clear();

  console.log(
    "%cInstagram Reel Extractor V3",
    GREEN
  );

  /********************************************************************
   * UI PANEL
   ********************************************************************/

  document
    .getElementById("__ig_v3_panel__")
    ?.remove();

  const panel =
    document.createElement("div");

  panel.id =
    "__ig_v3_panel__";

  Object.assign(
    panel.style,
    {
      position: "fixed",
      right: "20px",
      bottom: "20px",
      width: "340px",
      background: "#111",
      color: "#fff",
      padding: "16px",
      borderRadius: "12px",
      zIndex: "2147483647",
      fontFamily:
        "Arial, sans-serif",
      fontSize: "13px",
      boxShadow:
        "0 8px 30px rgba(0,0,0,.45)"
    }
  );

  const title =
    document.createElement("div");

  title.textContent =
    "Instagram Reel Extractor V3";

  Object.assign(
    title.style,
    {
      fontWeight: "700",
      fontSize: "15px",
      marginBottom: "8px"
    }
  );

  const status =
    document.createElement("div");

  status.textContent =
    "Detecting reel...";

  status.style.lineHeight =
    "1.5";

  const actions =
    document.createElement("div");

  Object.assign(
    actions.style,
    {
      marginTop: "12px",
      display: "flex",
      flexDirection: "column",
      gap: "7px"
    }
  );

  panel.append(
    title,
    status,
    actions
  );

  document.body.appendChild(
    panel
  );

  function setStatus(text) {
    status.textContent = text;
    console.log(text);
  }

  function makeButton(
    text,
    handler
  ) {
    const button =
      document.createElement("button");

    button.textContent =
      text;

    Object.assign(
      button.style,
      {
        border: "0",
        borderRadius: "7px",
        padding: "9px",
        cursor: "pointer",
        fontWeight: "600"
      }
    );

    button.onclick =
      handler;

    actions.appendChild(
      button
    );

    return button;
  }

  /********************************************************************
   * FIND ACTIVE VIDEO
   ********************************************************************/

  const videos =
    [...document.querySelectorAll("video")];

  if (!videos.length) {
    setStatus(
      "No reel video found."
    );

    console.error(
      "No <video> element found."
    );

    window.__IG_V3_RUNNING__ =
      false;

    return;
  }

  function visibility(v) {
    const r =
      v.getBoundingClientRect();

    const width =
      Math.max(
        0,
        Math.min(
          r.right,
          innerWidth
        ) -
        Math.max(
          r.left,
          0
        )
      );

    const height =
      Math.max(
        0,
        Math.min(
          r.bottom,
          innerHeight
        ) -
        Math.max(
          r.top,
          0
        )
      );

    return (
      width *
      height /
      Math.max(
        1,
        r.width *
        r.height
      )
    );
  }

  const target =
    videos
      .map(v => {
        let score =
          visibility(v) * 100;

        if (!v.paused)
          score += 100;

        if (v.currentTime > 0)
          score += 30;

        if (v.videoHeight >= 1280)
          score += 20;

        return {
          v,
          score
        };
      })
      .sort(
        (a, b) =>
          b.score -
          a.score
      )[0].v;

  if (
    !Number.isFinite(
      target.duration
    )
  ) {
    await new Promise(resolve => {
      target.addEventListener(
        "loadedmetadata",
        resolve,
        {
          once: true
        }
      );

      setTimeout(
        resolve,
        3000
      );
    });
  }

  const reelDuration =
    target.duration;

  const reelWidth =
    target.videoWidth;

  const reelHeight =
    target.videoHeight;

  console.log(
    "%cTARGET REEL",
    BLUE
  );

  console.table([
    {
      resolution:
        `${reelWidth}x${reelHeight}`,

      duration:
        Number.isFinite(
          reelDuration
        )
          ? reelDuration.toFixed(2) +
            " sec"
          : "unknown",

      currentTime:
        target.currentTime.toFixed(2),

      paused:
        target.paused,

      src:
        target.currentSrc
    }
  ]);

  setStatus(
    `Target: ${reelWidth}x${reelHeight} • ` +
    `${Number.isFinite(reelDuration)
      ? reelDuration.toFixed(2)
      : "?"} sec`
  );

  /********************************************************************
   * NETWORK MONITOR
   ********************************************************************/

  const networkObserved = [];

  let performanceObserver =
    null;

  try {
    performanceObserver =
      new PerformanceObserver(
        list => {
          for (
            const entry
            of list.getEntries()
          ) {
            const url =
              entry.name || "";

            if (
              /fbcdn\.net|cdninstagram\.com/i
                .test(url) &&
              /bytestart=|byteend=/i
                .test(url)
            ) {
              networkObserved.push({
                name: url,
                startTime:
                  entry.startTime
              });
            }
          }
        }
      );

    performanceObserver.observe({
      type: "resource",
      buffered: true
    });

  } catch {}

  /********************************************************************
   * CHECK CAPTURE SUPPORT
   ********************************************************************/

  const captureFunction =
    target.captureStream ||
    target.mozCaptureStream;

  if (
    typeof captureFunction !==
      "function" ||
    typeof MediaRecorder ===
      "undefined"
  ) {
    console.error(
      "%cThis browser cannot directly capture the media element.",
      RED
    );

    setStatus(
      "Browser does not support direct merged capture."
    );

    window.__IG_V3_RUNNING__ =
      false;

    return;
  }

  /********************************************************************
   * PICK BEST RECORDING FORMAT
   ********************************************************************/

  const mimeCandidates = [
    'video/mp4;codecs=avc1.42E01E,mp4a.40.2',
    "video/mp4",
    "video/webm;codecs=vp9,opus",
    "video/webm;codecs=vp8,opus",
    "video/webm"
  ];

  let selectedMime = "";

  for (
    const type
    of mimeCandidates
  ) {
    try {
      if (
        MediaRecorder
          .isTypeSupported(type)
      ) {
        selectedMime =
          type;

        break;
      }
    } catch {}
  }

  console.log(
    "Recording format:",
    selectedMime ||
      "browser default"
  );

  /********************************************************************
   * HELPERS
   ********************************************************************/

  async function seekToStart() {
    try {
      target.pause();

      if (
        Math.abs(
          target.currentTime
        ) < 0.05
      ) {
        target.currentTime = 0;
        return;
      }

      await new Promise(resolve => {
        let resolved =
          false;

        const done = () => {
          if (resolved)
            return;

          resolved = true;

          resolve();
        };

        target.addEventListener(
          "seeked",
          done,
          {
            once: true
          }
        );

        target.currentTime = 0;

        setTimeout(
          done,
          2500
        );
      });

    } catch {
      target.currentTime = 0;
    }
  }

  async function playVideo() {
    target.muted = false;
    target.volume = 1;
    target.playbackRate = 1;

    return target.play();
  }

  /********************************************************************
   * MAIN CAPTURE
   ********************************************************************/

  async function performCapture() {

    actions.innerHTML = "";

    setStatus(
      "Preparing reel..."
    );

    await seekToStart();

    /*
     * Briefly start playback so MediaSource tracks are active.
     */

    try {
      await playVideo();

    } catch (error) {

      console.warn(
        "Autoplay blocked:",
        error
      );

      actions.innerHTML = "";

      setStatus(
        "Browser blocked automatic playback. Click START below."
      );

      const startButton =
        makeButton(
          "START + MERGE REEL",
          async () => {
            startButton.disabled =
              true;

            try {
              await performCapture();
            } catch (e) {
              console.error(e);
            }
          }
        );

      return;
    }

    await sleep(200);

    /*
     * Capture active decoded media stream.
     */

    let mediaStream;

    try {
      mediaStream =
        captureFunction.call(
          target
        );

    } catch (error) {

      console.error(
        "captureStream failed:",
        error
      );

      setStatus(
        "captureStream failed."
      );

      window.__IG_V3_RUNNING__ =
        false;

      return;
    }

    /*
     * Reset back to frame zero after warming MediaSource.
     */

    target.pause();

    await seekToStart();

    await sleep(100);

    console.log(
      "%cCAPTURE STREAM TRACKS",
      BLUE
    );

    console.table(
      mediaStream
        .getTracks()
        .map(track => ({
          kind:
            track.kind,

          label:
            track.label,

          enabled:
            track.enabled,

          readyState:
            track.readyState
        }))
    );

    const videoTracks =
      mediaStream
        .getVideoTracks();

    const audioTracks =
      mediaStream
        .getAudioTracks();

    if (
      videoTracks.length === 0
    ) {
      console.error(
        "No video track available."
      );

      setStatus(
        "No video track captured."
      );

      window.__IG_V3_RUNNING__ =
        false;

      return;
    }

    if (
      audioTracks.length === 0
    ) {
      console.warn(
        "%cNo audio track detected yet. Output may be video-only.",
        ORANGE
      );
    }

    /*
     * High bitrate to keep AI/frame-analysis quality.
     */

    const pixels =
      reelWidth *
      reelHeight;

    let videoBitsPerSecond =
      8_000_000;

    if (
      pixels >=
      1080 * 1920
    ) {
      videoBitsPerSecond =
        12_000_000;
    }

    if (
      pixels >=
      1440 * 2560
    ) {
      videoBitsPerSecond =
        16_000_000;
    }

    const recorderOptions = {
      videoBitsPerSecond:
        videoBitsPerSecond,

      audioBitsPerSecond:
        192_000
    };

    if (selectedMime) {
      recorderOptions.mimeType =
        selectedMime;
    }

    let recorder;

    try {
      recorder =
        new MediaRecorder(
          mediaStream,
          recorderOptions
        );

    } catch {

      recorder =
        new MediaRecorder(
          mediaStream
        );
    }

    const chunks = [];

    recorder.ondataavailable =
      event => {
        if (
          event.data &&
          event.data.size > 0
        ) {
          chunks.push(
            event.data
          );
        }
      };

    const recorderStopped =
      new Promise(resolve => {

        recorder.addEventListener(
          "stop",
          resolve,
          {
            once: true
          }
        );

      });

    const captureStart =
      performance.now();

    recorder.start(1000);

    console.log(
      "%cMERGED RECORDING STARTED",
      GREEN
    );

    setStatus(
      `Recording merged reel... 0 / ` +
      `${reelDuration.toFixed(1)} sec\n` +
      `Do not switch reels.`
    );

    /*
     * Progress display.
     */

    const progressTimer =
      setInterval(() => {

        setStatus(
          `Recording merged reel...\n` +
          `${target.currentTime.toFixed(1)} / ` +
          `${reelDuration.toFixed(1)} sec\n` +
          `Do not switch reels.`
        );

      }, 500);

    try {
      await playVideo();

    } catch (error) {

      clearInterval(
        progressTimer
      );

      try {
        recorder.stop();
      } catch {}

      console.error(
        "Playback failed:",
        error
      );

      setStatus(
        "Playback failed."
      );

      window.__IG_V3_RUNNING__ =
        false;

      return;
    }

    /*
     * Wait until reel finishes.
     */

    await new Promise(resolve => {

      let finished =
        false;

      const finish = () => {

        if (finished)
          return;

        finished = true;

        resolve();
      };

      target.addEventListener(
        "ended",
        finish,
        {
          once: true
        }
      );

      const checker =
        setInterval(() => {

          if (
            Number.isFinite(
              target.duration
            ) &&
            target.currentTime >=
              target.duration -
                0.15
          ) {
            clearInterval(
              checker
            );

            finish();
          }

        }, 250);

      setTimeout(
        () => {
          clearInterval(
            checker
          );

          finish();
        },
        (
          reelDuration +
          12
        ) * 1000
      );

    });

    clearInterval(
      progressTimer
    );

    const captureEnd =
      performance.now();

    /*
     * Give encoder final frames/audio.
     */

    await sleep(300);

    if (
      recorder.state !==
      "inactive"
    ) {
      recorder.stop();
    }

    await recorderStopped;

    /*
     * Stop capture tracks.
     */

    mediaStream
      .getTracks()
      .forEach(track => {
        try {
          track.stop();
        } catch {}
      });

    /******************************************************************
     * BUILD MERGED FILE
     ******************************************************************/

    const finalMime =
      recorder.mimeType ||
      selectedMime ||
      "video/webm";

    const mergedBlob =
      new Blob(
        chunks,
        {
          type: finalMime
        }
      );

    const mergedURL =
      URL.createObjectURL(
        mergedBlob
      );

    const extension =
      finalMime.includes(
        "mp4"
      )
        ? "mp4"
        : "webm";

    const filename =
      `instagram_reel_${reelWidth}x${reelHeight}_` +
      `${reelDuration.toFixed(2)}s_merged.${extension}`;

    window.__IG_MERGED_BLOB__ =
      mergedBlob;

    window.__IG_MERGED_URL__ =
      mergedURL;

    /******************************************************************
     * NETWORK STREAM ANALYSIS
     ******************************************************************/

    setStatus(
      "Merged file ready. Checking raw CDN streams..."
    );

    let entries = [
      ...performance
        .getEntriesByType(
          "resource"
        )
        .map(e => ({
          name: e.name,
          startTime:
            e.startTime
        })),

      ...networkObserved
    ];

    const entrySeen =
      new Set();

    entries =
      entries.filter(e => {

        if (
          !/fbcdn\.net|cdninstagram\.com/i
            .test(
              e.name || ""
            )
        ) {
          return false;
        }

        if (
          !/bytestart=|byteend=/i
            .test(
              e.name || ""
            )
        ) {
          return false;
        }

        const key =
          e.name +
          "|" +
          Math.round(
            e.startTime || 0
          );

        if (
          entrySeen.has(key)
        ) {
          return false;
        }

        entrySeen.add(key);

        return true;
      });

    const groups =
      new Map();

    for (
      const entry
      of entries
    ) {

      let u;

      try {
        u =
          new URL(
            entry.name
          );

      } catch {
        continue;
      }

      const start =
        Number(
          u.searchParams.get(
            "bytestart"
          )
        );

      const end =
        Number(
          u.searchParams.get(
            "byteend"
          )
        );

      if (
        !Number.isFinite(start) ||
        !Number.isFinite(end)
      ) {
        continue;
      }

      const clean =
        new URL(u.href);

      clean.searchParams.delete(
        "bytestart"
      );

      clean.searchParams.delete(
        "byteend"
      );

      const key =
        clean.href;

      if (
        !groups.has(key)
      ) {
        groups.set(
          key,
          {
            sampleURL:
              u.href,

            firstSeen:
              Infinity,

            lastSeen:
              -Infinity,

            maxEnd:
              -1,

            requests:
              0
          }
        );
      }

      const g =
        groups.get(key);

      g.firstSeen =
        Math.min(
          g.firstSeen,
          entry.startTime
        );

      g.lastSeen =
        Math.max(
          g.lastSeen,
          entry.startTime
        );

      g.maxEnd =
        Math.max(
          g.maxEnd,
          end
        );

      g.requests++;
    }

    const rawStreams =
      [...groups.values()]
        .map(g => {

          const u =
            new URL(
              g.sampleURL
            );

          u.searchParams.set(
            "bytestart",
            "0"
          );

          u.searchParams.set(
            "byteend",
            String(
              g.maxEnd
            )
          );

          const sizeBytes =
            g.maxEnd + 1;

          const startDistance =
            Math.abs(
              g.firstSeen -
              captureStart
            );

          const occurredDuringCapture =
            g.lastSeen >=
              captureStart -
                1000 &&
            g.firstSeen <=
              captureEnd +
                1000;

          return {
            url:
              u.href,

            sizeBytes,

            sizeMB:
              sizeBytes /
              1024 /
              1024,

            firstSeen:
              g.firstSeen,

            lastSeen:
              g.lastSeen,

            requests:
              g.requests,

            startDistance,

            occurredDuringCapture
          };
        })
        .filter(
          s =>
            s.sizeBytes >
            30 * 1024
        );

    window.__IG_RAW_STREAMS__ =
      rawStreams;

    /*
     * Best-effort network candidates.
     * Merged recording above does NOT depend on this heuristic.
     */

    const likelyVideos =
      rawStreams
        .filter(
          s =>
            s.sizeMB >= 1
        )
        .sort(
          (a, b) => {

            const aScore =
              (
                a.occurredDuringCapture
                  ? 100000
                  : 0
              ) -
              a.startDistance +
              a.sizeMB *
                1000;

            const bScore =
              (
                b.occurredDuringCapture
                  ? 100000
                  : 0
              ) -
              b.startDistance +
              b.sizeMB *
                1000;

            return (
              bScore -
              aScore
            );
          }
        );

    const likelyAudio =
      rawStreams
        .filter(
          s =>
            s.sizeMB >=
              0.05 &&
            s.sizeMB <
              1
        )
        .sort(
          (a, b) => {

            if (
              !likelyVideos.length
            ) {
              return (
                b.sizeMB -
                a.sizeMB
              );
            }

            const video =
              likelyVideos[0];

            const da =
              Math.abs(
                a.firstSeen -
                video.firstSeen
              ) +
              Math.abs(
                a.lastSeen -
                video.lastSeen
              );

            const db =
              Math.abs(
                b.firstSeen -
                video.firstSeen
              ) +
              Math.abs(
                b.lastSeen -
                video.lastSeen
              );

            return da - db;
          }
        );

    const probableVideo =
      likelyVideos[0] ||
      null;

    const probableAudio =
      likelyAudio[0] ||
      null;

    window.__IG_MERGED_RESULT__ =
      {
        reel: {
          width:
            reelWidth,

          height:
            reelHeight,

          duration:
            reelDuration
        },

        merged: {
          blob:
            mergedBlob,

          url:
            mergedURL,

          filename,

          mimeType:
            finalMime,

          sizeMB:
            mergedBlob.size /
            1024 /
            1024
        },

        probableRawVideo:
          probableVideo,

        probableRawAudio:
          probableAudio,

        rawStreams
      };

    /******************************************************************
     * CONSOLE OUTPUT
     ******************************************************************/

    console.log("");

    console.log(
      "%cMERGED REEL READY",
      GREEN
    );

    console.table([
      {
        resolution:
          `${reelWidth}x${reelHeight}`,

        duration:
          `${reelDuration.toFixed(2)} sec`,

        format:
          finalMime,

        sizeMB:
          (
            mergedBlob.size /
            1024 /
            1024
          ).toFixed(2),

        audioTracks:
          audioTracks.length,

        videoTracks:
          videoTracks.length
      }
    ]);

    console.log(
      "%cMERGED FILE URL:",
      BLUE
    );

    console.log(
      mergedURL
    );

    if (
      probableVideo
    ) {
      console.log("");

      console.log(
        "%cPROBABLE RAW VIDEO URL:",
        BLUE
      );

      console.log(
        probableVideo.url
      );
    }

    if (
      probableAudio
    ) {
      console.log("");

      console.log(
        "%cPROBABLE RAW AUDIO URL:",
        BLUE
      );

      console.log(
        probableAudio.url
      );
    }

    console.log("");

    console.log(
      "Full result:",
      window.__IG_MERGED_RESULT__
    );

    /******************************************************************
     * DOWNLOAD
     ******************************************************************/

    function downloadMerged() {

      const a =
        document.createElement(
          "a"
        );

      a.href =
        mergedURL;

      a.download =
        filename;

      document.body.appendChild(
        a
      );

      a.click();

      a.remove();
    }

    /*
     * Attempt automatic download.
     */

    downloadMerged();

    /******************************************************************
     * UI BUTTONS
     ******************************************************************/

    actions.innerHTML =
      "";

    setStatus(
      `DONE ✓\n` +
      `${filename}\n` +
      `${(
        mergedBlob.size /
        1024 /
        1024
      ).toFixed(2)} MB\n\n` +
      `Audio tracks: ${audioTracks.length}\n` +
      `Video tracks: ${videoTracks.length}`
    );

    makeButton(
      "DOWNLOAD MERGED REEL",
      downloadMerged
    );

    makeButton(
      "OPEN MERGED REEL",
      () => {
        window.open(
          mergedURL,
          "_blank"
        );
      }
    );

    if (
      probableVideo
    ) {
      makeButton(
        "COPY RAW VIDEO URL",
        async () => {

          try {
            await navigator
              .clipboard
              .writeText(
                probableVideo.url
              );
          } catch {
            console.log(
              probableVideo.url
            );
          }
        }
      );
    }

    if (
      probableAudio
    ) {
      makeButton(
        "COPY RAW AUDIO URL",
        async () => {

          try {
            await navigator
              .clipboard
              .writeText(
                probableAudio.url
              );
          } catch {
            console.log(
              probableAudio.url
            );
          }
        }
      );
    }

    makeButton(
      "CLOSE PANEL",
      () => {
        panel.remove();
      }
    );

    try {
      performanceObserver
        ?.disconnect();
    } catch {}

    window.__IG_V3_RUNNING__ =
      false;

    return (
      window.__IG_MERGED_RESULT__
    );
  }

  /********************************************************************
   * START
   ********************************************************************/

  try {
    await performCapture();

  } catch (error) {

    console.error(
      error
    );

    setStatus(
      "Capture error. Check Console."
    );

    window.__IG_V3_RUNNING__ =
      false;
  }

})();