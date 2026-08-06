import { useMutation } from "@tanstack/react-query";
import { uploadReceipt } from "../api/receipt";

export function useUploadReceipt() {
  return useMutation({
    mutationFn: uploadReceipt,
  });
}   