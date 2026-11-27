import { useEffect, useState } from "react";

export function useGenerationSimulation() {
  const [running, setRunning] = useState(false);
  const [progress, setProgress] = useState(0);
  const [done, setDone] = useState(false);

  useEffect(() => {
    if (!running) {
      return;
    }

    const intervalId = setInterval(() => {
      setProgress((prev) => {
        if (prev >= 100) {
          clearInterval(intervalId);
          setRunning(false);
          setDone(true);
          return 100;
        }
        return prev + 4;
      });
    }, 120);

    return () => clearInterval(intervalId);
  }, [running]);

  const startSimulation = () => {
    setProgress(0);
    setDone(false);
    setRunning(true);
  };

  return { running, progress, done, startSimulation };
}
