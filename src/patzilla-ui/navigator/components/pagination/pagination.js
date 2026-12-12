// -*- coding: utf-8 -*-
// (c) 2013,2014 Andreas Motl, Elmyra UG
'use strict';

import {View} from 'marionette';

export const PaginationView = View.extend({
    tagName: 'div',
    //template: _.template($('#ops-pagination-template').html(), this.model),
    template: require('./pagination.html'),

    initialize: function(options) {
        console.log('PaginationView.initialize');
        this.listenTo(this.model, "commit", this.render);
        this.listenTo(this, "render", this.setup_ui);
        this.templateContext.config = navigatorApp.options.config;
        this.bottom_pager = options.bottom_pager;
        this.page_count = 0;
        this.current_page = 1;
    },

    templateContext: {
    },

    /*
    // Change Which Template Is Rendered For A View
    // https://github.com/marionettejs/backbone.marionette/blob/master/docs/marionette.view.md#change-which-template-is-rendered-for-a-view
    getTemplate: function() {

        // v2: always use compact pager
        return '#ops-pagination-template';

        // v1: use specific pager component
        if (navigatorApp.options.config.get('mode') == 'liveview') {
            return '#ops-pagination-template-liveview';
        } else if (this.model.get('searchmode') == 'subsearch') {
            return '#ops-pagination-template';
        } else {
            return '#ops-pagination-template';
        }
    },
    */

    setup_ui: function() {

        console.log('PaginationView.setup_ui');

        var _this = this;

        var datasource = this.model.get('datasource');
        var pagesize_choices = this.model.get('pagination_pagesize_choices');
        var page_size = this.model.get('page_size');
        var result_count = this.model.get('result_count');
        var maximum_results = this.get_maximum_results();
        var current_page = this.model.get('pagination_current_page');

        // google workaround: let's assume 1000 results to make the paging work
        if (datasource == 'google' && result_count == null) {
            result_count = 1000;
        }

        // compute number of pagination entries
        var page_count = 0;
        if (result_count > 0 && page_size > 0) {
            var need_pages = result_count / page_size;
            if (need_pages >= 1) {
                page_count = Math.ceil(need_pages);
            }
            page_count = _.min([page_count, Math.ceil(maximum_results / page_size)]);
        }


        if (page_count < 1) {
            this.page_count = 0;
            this.current_page = 1;
            $(this.el).hide();
            return;
        } else {
            $(this.el).show();
        }

        // 1. initialize pagination widget
        this.page_count = page_count;
        this.current_page = parseInt(current_page, 10) || 1;
        this.setup_pager();


        // 2.a create page size chooser
        $(this.el).find('.page-size-chooser ul').each(function(i, page_size_chooser) {
            $(this).empty();
            var self = this;
            _(pagesize_choices).map(function(entry) {
                var icon = '';
                if (entry == page_size) {
                    icon = '<i class="glyphicon glyphicon-check"></i>';
                } else {
                    icon = '<i class="glyphicon glyphicon-unchecked"></i>';
                }
                var entry_html = _.template('<li><a href="" data-value="<%= entry %>" class="dropdown-item"><%= icon %> <%= entry %></a></li>')({entry: entry, icon: icon});
                $(self).append(entry_html);
            });
        });

        // 2.b make links from page size chooser entries
        $(this.el).find('.page-size-chooser a').on('click', function(event) {
            event.preventDefault();
            var value = $(this).data('value');
            _this.model.set('page_size', value);
            navigatorApp.perform_search({reset: ['pagination_current_page']});
            return false;
        });

        // 2.c deactivate page size chooser
        if (this.model.get('searchmode') == 'subsearch') {
            $(this.el).find('.page-size-chooser > .dropdown-toggle').prop('disabled', true);
        }


    },

    setup_pager: function() {
        var _this = this;
        var pager = $(this.el).find('.pagination').last();
        var input = pager.find('input');

        // Detach handlers from previous renders.
        pager.off('.pager');
        input.off('.pager');

        pager.on('click.pager', 'a', function(event) {
            event.preventDefault();
            if ($(this).hasClass('disabled')) {
                return;
            }
            _this.set_page($(this).data('action'));
        });

        input.on('focus.pager', function() {
            $(this).val(_this.current_page).select();
        });

        input.on('blur.pager', function() {
            _this.set_page($(this).val());
        });

        input.on('keydown.pager', function(event) {
            if (event.key === 'Escape') {
                event.preventDefault();
                _this.render_pager();
                $(this).blur();
            } else if (event.key === 'Enter') {
                event.preventDefault();
                $(this).blur();
            }
        });

        this.render_pager();
    },

    render_pager: function() {
        var pager = $(this.el).find('.pagination').last();
        if (!pager.length) {
            return;
        }

        var page = this.current_page;
        var page_count = this.page_count;

        pager.find('input').val('Page ' + page + ' of ' + page_count);

        pager.find('a').removeClass('disabled').attr('aria-disabled', 'false');
        if (page <= 1) {
            pager.find('.first, .previous').addClass('disabled').attr('aria-disabled', 'true');
        }
        if (page >= page_count) {
            pager.find('.next, .last').addClass('disabled').attr('aria-disabled', 'true');
        }
    },

    set_page: function(page) {
        if (page === undefined) {
            return this.current_page;
        }

        var target = page;
        if (typeof target === 'string') {
            switch (target.toLowerCase()) {
                case 'first':
                    target = 1;
                    break;
                case 'prev':
                case 'previous':
                    target = this.current_page - 1;
                    break;
                case 'next':
                    target = this.current_page + 1;
                    break;
                case 'last':
                    target = this.page_count;
                    break;
            }
        }

        target = parseInt(target, 10);
        if (isNaN(target) || target < 1 || target > this.page_count) {
            this.render_pager();
            return false;
        }

        var previous_page = this.current_page;
        this.current_page = target;
        this.render_pager();

        if (target !== previous_page) {
            this.page_changed(target);
        }
        return target;
    },

    page_changed: function(page) {
        this.model.set('pagination_current_page', page);

        // scroll to window top
        if (this.bottom_pager) {
            $(window).scrollTop(0);
        }

        // TODO: untangle this by doing navigatorApp.perform_listsearch right here!?
        var search_options = this.get_search_options();
        $.extend(search_options, this.get_range(page));

        var flavor = navigatorApp.queryBuilderView.get_flavor();
        var reviewmode = navigatorApp.metadata.get('reviewmode');
        if (flavor == 'numberlist' && reviewmode != true) {
            navigatorApp.perform_numberlistsearch(search_options);
        } else {
            navigatorApp.perform_search(search_options);
        }
    },

    get_max_page: function() {
        return this.page_count;
    },

    onDomRefresh: function() {
        console.log('PaginationView.onDomRefresh');
    },

    get_maximum_results: function() {
        var maximum_results = this.model.get('maximum_results') || Infinity;
        return maximum_results;
    },

    get_range: function(page) {
        var page_size = this.model.get('page_size');
        //log('page_size:', page_size);
        var range_begin = (page - 1) * page_size + 1;
        var range_end = range_begin + page_size - 1;

        // limit range_end to maximum results per datasource
        range_end = _.min([range_end, this.get_maximum_results()]);

        var range = range_begin + '-' + range_end;
        return {range: range, range_begin: range_begin, range_end: range_end, page: page};
    },

    get_search_options: function() {
        var query_data = navigatorApp.queryBuilderView.get_common_form_data();
        //log('query_data:', query_data);
        var options = {
            'query_data': query_data,
        };
        return options;
    },

});
