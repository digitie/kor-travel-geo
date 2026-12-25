"use client";

import { useRef, type ComponentProps } from "react";
import { useTypedBeforeReady } from "@kor-travel/ui/typed-before-ready";

/** 값을 상태로 드는 글자 입력 칸. 화면이 준비되기 전에 적은 글자를 지우지 않는다. */
export function TypedInput(props: Omit<ComponentProps<"input">, "ref">) {
  const field = useRef<HTMLInputElement>(null);
  useTypedBeforeReady(field, props.value, props.onChange);
  return <input {...props} ref={field} />;
}
