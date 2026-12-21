from rest_framework.pagination import PageNumberPagination


class MaterialPaginator(PageNumberPagination):
    page_size = 2
    max_page_size = 10
    page_size_query_param = "page_size"
