package com.example.photoviewer;

import android.view.LayoutInflater;
import android.view.View;
import android.view.ViewGroup;
import android.widget.ImageView;
import android.widget.TextView;

import androidx.recyclerview.widget.RecyclerView;

import java.util.ArrayList;
import java.util.List;

/** 강의 자료 ch05 16~17p ImageAdapter 확장: 이미지 + 제목/본문/작성일, 검색 필터, 항목 클릭 */
public class ImageAdapter extends RecyclerView.Adapter<ImageAdapter.ImageViewHolder> {

    public interface OnItemClickListener {
        void onItemClick(Post post);
    }

    private final List<Post> allPosts;          // 서버에서 받은 전체 목록
    private final List<Post> imageList = new ArrayList<>(); // 화면에 보이는 목록 (검색 결과)
    private OnItemClickListener listener;

    public ImageAdapter(List<Post> posts) { // 생성자에서 이미지 목록 입력
        this.allPosts = posts;
        imageList.addAll(posts);
    }

    public void setOnItemClickListener(OnItemClickListener listener) {
        this.listener = listener;
    }

    /** 제목/본문/작성자에 검색어가 들어간 게시물만 보여 준다. 보이는 개수를 반환 */
    public int filter(String query) {
        imageList.clear();
        for (Post p : allPosts) {
            if (p.matches(query)) imageList.add(p);
        }
        notifyDataSetChanged();
        return imageList.size();
    }

    @Override
    public ImageViewHolder onCreateViewHolder(ViewGroup parent, int viewType) {
        // 이미지 항목을 나타낼 뷰 생성
        View view = LayoutInflater.from(parent.getContext()).inflate(R.layout.item_image, parent, false);
        return new ImageViewHolder(view);
    }

    @Override
    public void onBindViewHolder(ImageViewHolder holder, int position) {
        // 해당 위치의 이미지를 뷰에 설정
        Post post = imageList.get(position);
        if (post.bitmap != null) {
            holder.imageView.setImageBitmap(post.bitmap);
        } else {
            holder.imageView.setImageResource(android.R.drawable.ic_menu_report_image);
        }
        holder.titleView.setText(post.title.isEmpty() ? "(제목 없음)" : post.title);
        holder.textView.setText(post.text);
        holder.textView.setVisibility(post.text.isEmpty() ? View.GONE : View.VISIBLE);
        String meta = Post.shortDate(post.sortKey());
        if (!post.author.isEmpty()) meta += "  ·  작성자 " + post.author;
        if (post.publishedDate.isEmpty()) meta += "  ·  미게시";
        holder.metaView.setText(meta);
        if (!post.label.isEmpty()) {
            String chip = post.label + (post.count > 1 ? " x" + post.count : "");
            if (post.confidence >= 0) chip += String.format(java.util.Locale.US, "  %.0f%%", post.confidence * 100);
            holder.labelView.setText(chip);
            holder.labelView.setVisibility(View.VISIBLE);
        } else {
            holder.labelView.setVisibility(View.GONE);
        }
        holder.newView.setVisibility(post.isNew ? View.VISIBLE : View.GONE);
        holder.itemView.setOnClickListener(v -> {
            if (listener != null) listener.onItemClick(post);
        });
    }

    @Override
    public int getItemCount() {
        return imageList.size();
    }

    public static class ImageViewHolder extends RecyclerView.ViewHolder {
        ImageView imageView;
        TextView titleView;
        TextView textView;
        TextView metaView;
        TextView labelView;
        TextView newView;

        public ImageViewHolder(View itemView) {
            super(itemView);
            imageView = itemView.findViewById(R.id.imageViewItem); // item_image.xml에 있는 ImageView
            titleView = itemView.findViewById(R.id.textTitle);
            textView = itemView.findViewById(R.id.textBody);
            metaView = itemView.findViewById(R.id.textMeta);
            labelView = itemView.findViewById(R.id.textLabel);
            newView = itemView.findViewById(R.id.textNew);
        }
    }
}
