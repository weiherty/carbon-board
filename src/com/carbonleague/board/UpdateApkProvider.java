package com.carbonleague.board;

import android.content.ContentProvider;
import android.content.ContentValues;
import android.content.Context;
import android.database.Cursor;
import android.net.Uri;
import android.os.ParcelFileDescriptor;

import java.io.File;
import java.io.FileNotFoundException;

/**
 * 仅向系统安装器暴露已下载的更新 APK，避免使用外部存储或宽松的文件 URI。
 */
public class UpdateApkProvider extends ContentProvider {
    static final String AUTHORITY = "com.carbonleague.board.updatefiles";
    static final String APK_NAME = "CarbonBoard-update.apk";

    static Uri uriFor(Context context) {
        return new Uri.Builder()
                .scheme("content")
                .authority(AUTHORITY)
                .appendPath(APK_NAME)
                .build();
    }

    @Override
    public boolean onCreate() {
        return true;
    }

    @Override
    public Cursor query(Uri uri, String[] projection, String selection, String[] selectionArgs, String sortOrder) {
        return null;
    }

    @Override
    public String getType(Uri uri) {
        return "application/vnd.android.package-archive";
    }

    @Override
    public Uri insert(Uri uri, ContentValues values) {
        return null;
    }

    @Override
    public int delete(Uri uri, String selection, String[] selectionArgs) {
        return 0;
    }

    @Override
    public int update(Uri uri, ContentValues values, String selection, String[] selectionArgs) {
        return 0;
    }

    @Override
    public ParcelFileDescriptor openFile(Uri uri, String mode) throws FileNotFoundException {
        if (uri == null || uri.getLastPathSegment() == null
                || !APK_NAME.equals(uri.getLastPathSegment())) {
            throw new FileNotFoundException("Unknown update file");
        }
        Context ctx = getContext();
        if (ctx == null) throw new FileNotFoundException("No context");
        File apk = new File(new File(ctx.getFilesDir(), "updates"), APK_NAME);
        if (!apk.exists() || apk.length() == 0) throw new FileNotFoundException("Update APK missing");
        return ParcelFileDescriptor.open(apk, ParcelFileDescriptor.MODE_READ_ONLY);
    }
}
