<script setup lang="ts">
import { computed } from "vue";
import { Check, ChefHat, Clock3, RefreshCw } from "lucide-vue-next";
import {
  dateLabel,
  pickupCode,
  statuses,
  type Order,
  type Status,
} from "./api";

const props = defineProps<{
  orders: Order[];
  loading: boolean;
  error: string;
  busy: number | null;
}>();
const emit = defineEmits<{
  refresh: [];
  advance: [id: number, status: Status];
}>();
const columns = [
  { status: "pending", next: "preparing", button: "接单制作", icon: Clock3 },
  { status: "preparing", next: "ready", button: "制作完成", icon: ChefHat },
  { status: "ready", next: "completed", button: "确认取餐", icon: Check },
] as const;
const recent = computed(() =>
  props.orders.filter((order) => order.status === "completed").slice(0, 6),
);
</script>

<template>
  <div class="view-header">
    <div>
      <span class="eyebrow">BARISTA STATION</span>
      <h1>制作看板</h1>
      <p>接单、制作和取餐进度。</p>
    </div>
    <button
      class="button secondary"
      :disabled="loading"
      @click="emit('refresh')"
    >
      <RefreshCw :size="16" /> 刷新订单
    </button>
  </div>
  <p v-if="error" class="alert" role="alert">{{ error }}</p>
  <div class="kitchen-grid" :aria-busy="loading">
    <section
      v-for="column in columns"
      :key="column.status"
      class="board-column"
    >
      <header>
        <span class="board-icon" :class="column.status"
          ><component :is="column.icon" :size="18"
        /></span>
        <h2>{{ statuses[column.status] }}</h2>
        <span class="board-count">{{
          orders.filter((order) => order.status === column.status).length
        }}</span>
      </header>
      <div
        v-if="!orders.some((order) => order.status === column.status)"
        class="board-empty"
      >
        {{ loading ? "正在读取订单…" : "暂无订单" }}
      </div>
      <article
        v-for="order in orders.filter((item) => item.status === column.status)"
        :key="order.id"
        class="ticket"
      >
        <div class="ticket-title">
          <strong>取餐号 {{ pickupCode(order.id) }}</strong
          ><span>{{ dateLabel(order.created_at) }}</span>
        </div>
        <p class="muted">
          {{ order.customer_name
          }}<span v-if="order.employee_name"> · {{ order.employee_name }}</span>
        </p>
        <ul class="item-list">
          <li v-for="item in order.items" :key="item.id">
            <span>{{ item.product_name }}</span
            ><strong>× {{ item.quantity }}</strong>
          </li>
        </ul>
        <button
          class="button primary"
          :disabled="busy !== null"
          @click="emit('advance', order.id, column.next)"
        >
          {{ busy === order.id ? "处理中…" : column.button }}
        </button>
      </article>
    </section>
  </div>
  <section v-if="recent.length" class="panel completed-panel">
    <h2>最近完成</h2>
    <div v-for="order in recent" :key="order.id" class="completed-line">
      <strong>{{ order.order_no }}</strong
      ><span>{{ order.employee_name }}</span
      ><span>{{ dateLabel(order.completed_at) }}</span>
    </div>
  </section>
</template>
