// The waveform is the exact min/max of all interleaved samples in each column.
// Full blocks cost two Int16 values per 128 samples. At the edges of a column
// use the original PCM so even a single-sample transient stays in its own pixel.
function waveformPeaks(samples, rate, channels) {
  const block = 128;
  const bounds = new Int16Array(2 * Math.ceil(samples.length / block));
  let peak = 1;
  for (let start = 0, j = 0; start < samples.length; start += block) {
    let low = 0, high = 0;
    const end = Math.min(start + block, samples.length);
    for (let i = start; i < end; i++) {
      const value = samples[i];
      if (value < low) low = value;
      if (value > high) high = value;
    }
    bounds[j++] = low;
    bounds[j++] = high;
    peak = Math.max(peak, -low, high);
  }
  function columns(width, index) {
    const result = new Int16Array(2 * width);
    let first = index(0);
    for (let x = 0; x < width; x++) {
      let i = Math.max(0, first), low = 0, high = 0;
      first = index(x + 1);
      const end = Math.min(first, samples.length);
      const aligned = Math.min(end, Math.ceil(i / block) * block);
      for (; i < aligned; i++) {
        low = Math.min(low, samples[i]);
        high = Math.max(high, samples[i]);
      }
      for (let j = 2 * (i / block); i + block <= end; i += block) {
        low = Math.min(low, bounds[j++]);
        high = Math.max(high, bounds[j++]);
      }
      for (; i < end; i++) {
        low = Math.min(low, samples[i]);
        high = Math.max(high, samples[i]);
      }
      result[2 * x] = low;
      result[2 * x + 1] = high;
    }
    return result;
  }
  // Swiping, comparing and recolouring reuse the same column boundaries.
  // Two rows in paired mode alternate between two windows on every redraw.
  // Keep just those two entries, bounded independently of zoom history.
  let last, previous;
  function forView(start, span, width) {
    if (last && start === last.start && span === last.span && width === last.width)
      return last.values;
    if (previous && start === previous.start && span === previous.span && width === previous.width) {
      const hit = previous;
      previous = last;
      last = hit;
      return hit.values;
    }
    const values = columns(width, (x) =>
      Math.floor((start + (x * span) / width) * rate) * channels);
    previous = last;
    last = { start, span, width, values };
    return values;
  }
  return { peak, columns, forView };
}
