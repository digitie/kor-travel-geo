"use client";

import { useRef, type ComponentProps } from "react";
import { useDraftBeforeReady, useTypedBeforeReady } from "@kor-travel/ui/typed-before-ready";

/** 값을 상태로 드는 입력 칸과 체크박스. 화면이 준비되기 전에 적은 글자와 고른 값을 지우지 않는다. */
export function TypedInput(props: Omit<ComponentProps<"input">, "ref">) {
  const field = useRef<HTMLInputElement>(null);
  useTypedBeforeReady(field, props.type === "checkbox" ? props.checked : props.value, props.onChange);
  return <input {...props} ref={field} />;
}

/** `TypedInput`과 같은 일을 하는 고르는 칸. */
export function TypedSelect(props: Omit<ComponentProps<"select">, "ref">) {
  const field = useRef<HTMLSelectElement>(null);
  useTypedBeforeReady(field, props.value, props.onChange);
  return <select {...props} ref={field} />;
}

/** `TypedInput`과 같은 일을 하는 글 상자. 처음부터 글이 들어 있어도 먼저 적은 글이 남는다. */
export function TypedTextarea(props: Omit<ComponentProps<"textarea">, "ref">) {
  const field = useRef<HTMLTextAreaElement>(null);
  const draft = useDraftBeforeReady(field);
  useTypedBeforeReady(field, props.value, props.onChange);
  return <textarea {...props} {...draft} ref={field} />;
}
