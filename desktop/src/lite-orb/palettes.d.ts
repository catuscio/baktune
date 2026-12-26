export declare const orbPalettes: {
    readonly lilac: {
        readonly ko: "제비꽃";
        readonly en: "Jebikkot";
        readonly colors: readonly ["#5644D8", "#8A7FFF", "#FFDCFF", "#AFC9FF"];
    };
    readonly sorbet: {
        readonly ko: "봄빛";
        readonly en: "Bombit";
        readonly colors: readonly ["#E65747", "#F5C46B", "#FAEB95", "#90DCCA"];
    };
    readonly sunset: {
        readonly ko: "노을";
        readonly en: "Noeul";
        readonly colors: readonly ["#E35252", "#EC5F4A", "#FC9E42", "#FB7B52"];
    };
    readonly citrus: {
        readonly ko: "유자";
        readonly en: "Yuja";
        readonly colors: readonly ["#FE8504", "#FED41A", "#F8EFE3", "#39AC00"];
    };
    readonly ocean: {
        readonly ko: "바다";
        readonly en: "Bada";
        readonly colors: readonly ["#304B8E", "#4688BD", "#F0EFE0", "#83D7EA"];
    };
};
export type OrbPalette = keyof typeof orbPalettes;
export declare function orbBackground(key: OrbPalette): string;
