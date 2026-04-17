export function SupportRecognition() {
  return (
    <div className="flex items-center justify-center">
      <div className="max-w-180 h-screen flex flex-col items-center justify-center gap-4 p-6">
        <h1 className="text-2xl font-semibold text-foreground">
          Speech Recognition Not Supported
        </h1>
        <p className="text-muted-foreground text-center">
          Unfortunately, your browser does not support the Speech Recognition
          API, which is required for this demo to function. Please try using the
          latest version of Chrome or Edge for the best experience.
        </p>
      </div>
    </div>
  );
}
