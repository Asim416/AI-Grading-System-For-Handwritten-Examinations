import express from 'express';
import cors from 'cors';
import fs from 'fs';
import { supabase } from './supabase.js';
import { createBatchAndUploadPDF } from './batchService.js';

const app = express();
app.use(cors());
app.use(express.json());

/**
 * Generate signed URL for viewing images
 */
app.get('/signed-page-url', async (req, res) => {
  const { path } = req.query;

  const { data, error } = await supabase
    .storage
    .from('exam-files')
    .createSignedUrl(path, 60); // valid for 60 sec

  if (error) return res.status(500).json({ error });
  res.json({ url: data.signedUrl });
});

/**
 * Example batch creation endpoint
 * (file upload should be via multipart in real app)
 */
app.post('/create-batch', async (req, res) => {
  try {
    const fileBuffer = fs.readFileSync('sample.pdf'); // demo
    const batch = await createBatchAndUploadPDF(
      req.body.teacherId,
      req.body.title,
      fileBuffer,
      'exam.pdf'
    );
    res.json(batch);
  } catch (err) {
    res.status(500).json({ error: err.message });
  }
});

app.listen(process.env.PORT, () =>
  console.log(`Server running on port ${process.env.PORT}`)
);
