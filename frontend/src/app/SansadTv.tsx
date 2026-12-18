"use client";
// Sansad TV 1's live video, at the address sansad.in's own settings give. The player is
// YouTube's, which brings its own scripts and cookies, so it loads only when the citizen
// taps it. Without script the tap opens the player on its own page.
import { useState } from "react";

export function SansadTv({ url, label, title }: { url: string; label: string; title: string }) {
  const [playing, setPlaying] = useState(false);
  if (playing) {
    const autoplay = new URL(url);
    autoplay.searchParams.set("autoplay", "1");
    return (
      <div className="video">
        <iframe
          src={autoplay.toString()}
          title={title}
          allow="autoplay; encrypted-media; picture-in-picture; fullscreen"
          allowFullScreen
          referrerPolicy="strict-origin-when-cross-origin"
        />
      </div>
    );
  }
  return (
    <a
      className="video"
      href={url}
      onClick={(event) => {
        event.preventDefault();
        setPlaying(true);
      }}
    >
      <span className="play" aria-hidden="true">
        ▶
      </span>
      {label}
    </a>
  );
}
