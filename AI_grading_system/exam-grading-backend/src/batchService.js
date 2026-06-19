import { supabase } from './supabase.js';
import { v4 as uuidv4 } from 'uuid';

export async function createBatchAndUploadPDF(
  teacherId,
  title,
  fileBuffer,
  filename
) {
  const batchId = uuidv4();
  const storagePath = `${batchId}/originals/${filename}`;

  // Upload PDF to storage
  const { error: uploadError } = await supabase
    .storage
    .from('exam-files')
    .upload(storagePath, fileBuffer, {
      contentType: 'application/pdf',
      upsert: true
    });

  if (uploadError) throw uploadError;

  // Insert DB record
  const { data, error: dbError } = await supabase
    .from('exam_batches')
    .insert({
      id: batchId,
      teacher_id: teacherId,
      title,
      storage_url: storagePath,
      status: 'uploaded'
    })
    .select()
    .single();

  if (dbError) throw dbError;

  return data;
}
