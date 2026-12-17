import black from "../../assets/brand/symbol-black.svg";
import white from "../../assets/brand/symbol-white.svg";

export function Wordmark({ dark }: { dark: boolean }) {
  return (
    <img src={dark ? white : black} width={40} height={40} alt="BakTune" />
  );
}
