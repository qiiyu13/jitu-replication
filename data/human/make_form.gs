// Paste into https://script.google.com (New project), save, choose makeForm, click Run, approve access.
// The log prints the edit link and the share link.
function makeForm() {
  var f = FormApp.create('Pertanyaan untuk Dashboard Toko Online — Penelitian UNNES');
  f.setDescription(
    'Terima kasih sudah membantu! Penelitian ini menguji sistem yang menjawab pertanyaan bisnis dalam bahasa sehari-hari.\n\n' +
    'BAYANGKAN: Anda manajer sebuah toko online besar (marketplace) di Brasil. Datanya mencakup tahun 2016–2018: ' +
    'pesanan, produk dan kategorinya, harga dan ongkos kirim, pembayaran (kartu, boleto, cicilan), pengiriman dan waktu sampai, ' +
    'ulasan dan rating pelanggan, penjual, serta lokasi pelanggan dan penjual per negara bagian (misalnya São Paulo, Rio de Janeiro).\n\n' +
    'TUGAS: Tulis 7 pertanyaan yang ingin Anda tanyakan ke dashboard toko ini.\n' +
    '• Pakai bahasa Indonesia, gaya Anda sendiri. Boleh santai, boleh singkatan, seperti chat ke rekan kerja.\n' +
    '• Satu kotak, satu pertanyaan. Variasikan topiknya.\n' +
    '• Jangan memakai ChatGPT atau AI lain, dan jangan menyalin contoh dari internet.\n' +
    '• Tidak ada jawaban benar atau salah. Sekitar 10–15 menit.\n\n' +
    'Tidak ada nama atau email yang dikumpulkan. Pertanyaan Anda akan dipublikasikan tanpa identitas sebagai bagian dari data penelitian.');
  f.setCollectEmail(false);
  f.setLimitOneResponsePerUser(false);
  f.setProgressBar(false);
  f.setConfirmationMessage('Terima kasih! Jawaban Anda sudah tersimpan.');

  f.addMultipleChoiceItem().setTitle('Seberapa sering Anda membaca laporan atau data penjualan?')
    .setChoiceValues(['Hampir tidak pernah', 'Kadang-kadang', 'Sering / bagian dari pekerjaan']).setRequired(true);

  for (var i = 1; i <= 6; i++) {
    f.addTextItem().setTitle('Pertanyaan ' + i).setRequired(true);
  }
  f.addTextItem().setTitle('Pertanyaan 7')
    .setHelpText('Tulis satu pertanyaan yang menurut Anda mungkin TIDAK bisa dijawab dari data toko ini.')
    .setRequired(true);

  f.addCheckboxItem().setTitle('Pernyataan')
    .setChoiceValues([
      'Saya menulis semua pertanyaan di atas sendiri, tanpa bantuan AI.',
      'Saya setuju pertanyaan saya dipakai dan dipublikasikan tanpa identitas untuk penelitian ini.'])
    .setValidation(FormApp.createCheckboxValidation().requireSelectExactly(2).setHelpText('Mohon centang keduanya.').build())
    .setRequired(true);

  Logger.log('Edit:  ' + f.getEditUrl());
  Logger.log('Share: ' + f.getPublishedUrl());
}
