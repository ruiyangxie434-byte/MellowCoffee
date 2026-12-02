<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref, watch } from "vue";
import { init, use, type EChartsType } from "echarts/core";
import { LineChart } from "echarts/charts";
import { GridComponent, TooltipComponent } from "echarts/components";
import { CanvasRenderer } from "echarts/renderers";
import type { Dashboard } from "./api";

use([LineChart, GridComponent, TooltipComponent, CanvasRenderer]);
const props = defineProps<{ points: Dashboard["trend"] }>();
const region = ref<HTMLElement>();
let chart: EChartsType | undefined;
let resize: ResizeObserver | undefined;
function draw() {
  chart?.setOption({
    grid: { top: 15, right: 29, left: 50, bottom: 28 },
    tooltip: {
      trigger: "axis",
      valueFormatter: (value: unknown) => "¥" + Number(value).toFixed(2),
    },
    xAxis: {
      type: "category",
      boundaryGap: false,
      data: props.points.map((point) => point.date.slice(5)),
      axisLabel: { color: "#74645a" },
      axisLine: { lineStyle: { color: "#e6dbd0" } },
    },
    yAxis: {
      type: "value",
      axisLabel: { color: "#74645a", formatter: "¥{value}" },
      splitLine: { lineStyle: { color: "#eee6dd" } },
    },
    series: [
      {
        name: "已完成订单金额",
        type: "line",
        smooth: true,
        symbol: "circle",
        symbolSize: 7,
        data: props.points.map((point) => Number(point.revenue)),
        itemStyle: { color: "#53654b" },
        lineStyle: { color: "#53654b", width: 3 },
        areaStyle: { color: "#cfd9c8", opacity: 0.45 },
      },
    ],
  });
}
onMounted(() => {
  if (!region.value) return;
  chart = init(region.value);
  draw();
  resize = new ResizeObserver(() => chart?.resize());
  resize.observe(region.value);
});
watch(() => props.points, draw);
onBeforeUnmount(() => {
  resize?.disconnect();
  chart?.dispose();
});
</script>

<template>
  <div
    ref="region"
    class="sales-chart"
    role="img"
    :aria-label="
      '近七天已完成订单金额，分别为 ' +
      points.map((point) => point.date + ' ' + point.revenue + '元').join('，')
    "
  ></div>
</template>
