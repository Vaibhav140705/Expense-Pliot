import api from "./client";

export const uploadReceipt = async (
  file: File,
) => {
  const formData = new FormData();

  formData.append("file", file);

  const response = await api.post(
    "/receipts/upload",
    formData,
    {
      headers: {
        "Content-Type": "multipart/form-data",
      },
    },
  );

  return response.data;
};