<script setup lang="ts">
import { ref } from "vue";
import { ClipboardList, RefreshCw, Star } from "lucide-vue-next";
import {
  api,
  currency,
  dateLabel,
  errorText,
  pickupCode,
  statuses,
  type Order,
} from "./api";

defineProps<{ orders: Order[]; loading: boolean; error: string }>();
const emit = defineEmits<{ refresh: [] }>();
const selected = ref<number | null>(null);
const stars = ref(5);
const comment = ref("");
const reviewError = ref("");
const saving = ref(false);
function choose(id: number) {
  selected.value = id;
  stars.value = 5;
  comment.value = "";
  reviewError.value = "";
}
async function submit(id: number) {
  saving.value = true;
  reviewError.value = "";
  try {
    await api("/orders/" + id + "/review", "POST", {
      rating: stars.value,
      comment: comment.value.trim(),
    });
    selected.value = null;
    emit("refresh");
  } catch (error) {
    reviewError.value = errorText(error);
  } finally {
    saving.value = false;
  }
}
</script>

<template>
  <div class="view-header">
    <div>
      <span class="eyebrow">MY ORDERS</span>
      <h1>我的订单</h1>
      <p>查看制作进度、取餐号和历史评价。</p>
    </div>
    <button
      class="button secondary"
      @click="emit('refresh')"
      :disabled="loading"
    >
      <RefreshCw :size="16" /> 刷新
    </button>
  </div>
  <p v-if="error" class="alert" role="alert">{{ error }}</p>
  <div v-else-if="loading && !orders.length" class="empty-block">
    正在读取订单…
  </div>
  <div v-else-if="!orders.length" class="empty-block">
    <ClipboardList :size="32" /><strong>还没有订单</strong
    ><a class="button primary" href="#/menu">浏览菜单</a>
  </div>
  <div v-else class="history-list">
    <article v-for="order in orders" :key="order.id" class="panel history-card">
      <div class="history-head">
        <div>
          <span class="order-number">{{ order.order_no }}</span
          ><span class="muted">{{ dateLabel(order.created_at) }}</span>
        </div>
        <span class="status" :class="order.status">{{
          statuses[order.status]
        }}</span>
      </div>
      <h2 v-if="order.status === 'ready'" class="pickup">
        取餐号 {{ pickupCode(order.id) }}
      </h2>
      <ul class="item-list">
        <li v-for="item in order.items" :key="item.id">
          <span>{{ item.product_name }} × {{ item.quantity }}</span
          ><span>{{ currency(item.subtotal) }}</span>
        </li>
      </ul>
      <div class="history-foot">
        <div v-if="order.review" class="review-display">
          <Star :size="16" fill="currentColor" /> {{ order.review.rating }} 分
          <span v-if="order.review.comment">{{ order.review.comment }}</span>
        </div>
        <button
          v-else-if="order.status === 'completed' && selected !== order.id"
          class="button secondary"
          @click="choose(order.id)"
        >
          评价订单
        </button>
        <span v-else></span>
        <strong>{{ currency(order.total_amount) }}</strong>
      </div>
      <form
        v-if="selected === order.id"
        class="review-form"
        @submit.prevent="submit(order.id)"
      >
        <div class="stars" role="group" aria-label="选择星级">
          <button
            v-for="n in 5"
            :key="n"
            type="button"
            :aria-label="n + '星'"
            :aria-pressed="n === stars"
            @click="stars = n"
          >
            <Star :size="22" :fill="n <= stars ? 'currentColor' : 'none'" />
          </button>
        </div>
        <label
          >评价内容<textarea
            v-model="comment"
            maxlength="500"
            rows="2"
            placeholder="说说你的体验（选填）"
          ></textarea>
        </label>
        <p v-if="reviewError" class="alert" role="alert">{{ reviewError }}</p>
        <div class="form-actions">
          <button
            type="button"
            class="button secondary"
            @click="selected = null"
          >
            取消</button
          ><button class="button primary" :disabled="saving">提交评价</button>
        </div>
      </form>
    </article>
  </div>
</template>
