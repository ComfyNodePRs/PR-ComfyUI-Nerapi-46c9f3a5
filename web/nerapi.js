import { app } from "../../scripts/app.js";

// nano-banana-2 专属比例；选 nano-banana-pro 时从下拉里隐藏
const EXTRA_RATIOS = ["1:4", "4:1", "1:8", "8:1"];
const BASE_RATIOS = ["auto", "1:1", "16:9", "9:16", "4:3", "3:4", "3:2", "2:3", "5:4", "4:5", "21:9"];

app.registerExtension({
    name: "Nerapi.NanoBanana.RatioFilter",
    async beforeRegisterNodeDef(nodeType, nodeData) {
        if (nodeData.name !== "NerapiNanoBanana") return;

        const onNodeCreated = nodeType.prototype.onNodeCreated;
        nodeType.prototype.onNodeCreated = function () {
            const ret = onNodeCreated ? onNodeCreated.apply(this, arguments) : undefined;

            const modelW = this.widgets && this.widgets.find((w) => w.name === "模型");
            const ratioW = this.widgets && this.widgets.find((w) => w.name === "比例");
            if (!modelW || !ratioW) return ret;

            const applyFilter = () => {
                const isPro = modelW.value === "nano-banana-pro";
                const allowed = isPro ? BASE_RATIOS.slice() : BASE_RATIOS.concat(EXTRA_RATIOS);
                ratioW.options.values = allowed;
                // 当前选中的比例若已不被允许（例如从 2 切回 pro），回退到 1:1
                if (!allowed.includes(ratioW.value)) {
                    ratioW.value = "1:1";
                }
            };

            const origCallback = modelW.callback;
            modelW.callback = function () {
                const r = origCallback ? origCallback.apply(this, arguments) : undefined;
                applyFilter();
                return r;
            };

            applyFilter();
            return ret;
        };
    },
});
