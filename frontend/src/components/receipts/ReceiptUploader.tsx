import { useState } from "react";
import toast from "react-hot-toast";

import { useUploadReceipt } from "../../hooks/useReceiptMutations";

function ReceiptUploader() {
  const [file, setFile] = useState<File | null>(
    null,
  );

  const uploadMutation =
    useUploadReceipt();

  async function handleUpload() {
    if (!file) {
      toast.error(
        "Please select a receipt."
      );
      return;
    }

    try {
      await uploadMutation.mutateAsync(
        file,
      );

      toast.success(
        "Receipt uploaded!"
      );

      setFile(null);
    } catch {
      toast.error(
        "Upload failed."
      );
    }
  }

  return (
    <div className="rounded-xl border bg-white p-6 shadow">
      <h2 className="mb-4 text-xl font-semibold">
        Upload Receipt
      </h2>

      <input
        type="file"
        accept="image/*"
        onChange={(e) =>
          setFile(
            e.target.files?.[0] ?? null
          )
        }
      />

      {file && (
        <p className="mt-3 text-sm text-gray-500">
          {file.name}
        </p>
      )}

      <button
        onClick={handleUpload}
        disabled={uploadMutation.isPending}
        className="mt-5 rounded-lg bg-blue-600 px-5 py-2 text-white hover:bg-blue-700 disabled:opacity-50"
      >
        {uploadMutation.isPending
          ? "Uploading..."
          : "Upload Receipt"}
      </button>
    </div>
  );
}

export default ReceiptUploader;