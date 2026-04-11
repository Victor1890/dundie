import { cn } from "@/modules/ui/utils";
import { AudioWaveform } from "lucide-react";

const ASSISTANT = {
  name: "Melody",
};

export default function VoiceAvatarPage() {
  return (
    <div className="h-screen flex flex-col lg:flex-row">
      {/* Voice/Call Interface Section */}
      <div className="flex-1 flex flex-col items-center justify-center p-6 lg:p-12 relative">
        {/* Header */}
        <header className="absolute top-6 left-6 flex items-center gap-2 text-primary">
          <AudioWaveform className="w-5 h-5" />
          <span className="text-sm font-medium">Assistant-AI</span>
        </header>

        {/* Song Info */}
        <div className="text-center mb-8">
          <h1 className="text-2xl md:text-3xl font-semibold text-foreground">
            {ASSISTANT.name}
          </h1>
        </div>

        {/* Avatar */}
        {/* <VoiceAvatar isPlaying={isPlaying} artistName={SONG_INFO.artist} /> */}

        {/* Lyrics Toggle */}
        <button
          // onClick={() => setShowLyrics(!showLyrics)}
          className="mt-8 px-4 py-2 rounded-full bg-secondary text-secondary-foreground text-sm font-medium transition-all hover:bg-secondary/80 lg:hidden"
        >
          {/* {showLyrics ? "Hide Lyrics" : "Show Lyrics"} */}
        </button>

        {/* Controls */}
        <div className="absolute bottom-6 left-6 right-6">
          {/* <PlayerControls
              isPlaying={isPlaying}
              isMuted={isMuted}
              onPlayPause={handlePlayPause}
              onMute={handleMute}
              onPrevious={handlePrevious}
              onNext={handleNext}
              currentTime={currentTime}
              duration={SONG_INFO.duration}
              onSeek={handleSeek}
            /> */}
        </div>
      </div>

      {/* Lyrics Section */}
      <div
        className={cn(
          "flex-1 bg-[--player-background] p-6 lg:p-12 overflow-y-auto transition-all",
          // showLyrics ? "max-h-full opacity-100" : "max-h-0 opacity-0",
        )}
      >
        <div className="h-full relative">
          {/* Sync indicator */}
          <div className="absolute bottom-6 left-1/2 -translate-x-1/2 z-10">
            <div className="flex items-center gap-2 px-4 py-2 bg-(--player-highlight)/90 backdrop-blur-sm rounded-full shadow-lg">
              <div className="flex items-center gap-1">
                <span className="w-0.5 h-3 bg-foreground rounded-full animate-pulse" />
                <span className="w-0.5 h-4 bg-foreground rounded-full animate-pulse delay-75" />
                <span className="w-0.5 h-2 bg-foreground rounded-full animate-pulse delay-150" />
              </div>
              <span className="text-sm font-medium text-foreground">Sync</span>
            </div>
          </div>

          {/* <LyricsDisplay
              lyrics={SAMPLE_LYRICS}
              currentTime={currentTime}
              isPlaying={isPlaying}
            /> */}
        </div>
      </div>
    </div>
  );
}
