import black from "../../assets/brand/wordmark-black.png";
import white from "../../assets/brand/wordmark-white.png";

export function Wordmark({ dark }: { dark: boolean }) {
  return (
    <img src={dark ? white : black} width={150} height={40} alt="BakTune" />
  );
}
